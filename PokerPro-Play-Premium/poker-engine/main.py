"""PokerKit-backed hand service with optional PostgreSQL state persistence.

Node owns authentication, seating and Socket.IO. This service owns the rules and
state of each hand. The in-memory mode is for local tests only; production must
set DATABASE_URL so hands survive process restarts and concurrent workers.
"""
from __future__ import annotations

import os
import pickle
import secrets
import threading
from functools import partial
from typing import Any

import psycopg
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from pokerkit import (
    Automation,
    Mode,
    NoLimitTexasHoldem,
    OmahaHoldemHand,
    PotLimitOmahaHoldem,
)
from pokerkit.utilities import rake as pokerkit_rake

app = FastAPI(title="PokerPro PokerKit Engine", version="0.3.0")
_games: dict[str, dict[str, Any]] = {}
_lock = threading.RLock()
_API_KEY = os.getenv("POKERKIT_API_KEY", "")
_DATABASE_URL = os.getenv("DATABASE_URL", "")
_TABLE = "pokerkit_games"


class OmahaFiveCardHand(OmahaHoldemHand):
    """PLO5 hand evaluator: choose exactly 2 of 5 hole cards and 3 board cards.

    Keep OmahaHoldemHand.hole_card_count at 2: that value is the number of
    private cards used to form the five-card hand, not the number dealt.
    The game class below separately deals five private cards.
    """


class PotLimitOmahaFiveCardHoldem(PotLimitOmahaHoldem):
    """PLO5 variant; deal five hole cards but retain Omaha's 2+3 evaluation."""

    hole_dealing_count = 5
    hand_types = (OmahaFiveCardHand,)


class CreateGame(BaseModel):
    table_id: str = Field(min_length=1, max_length=100)
    variant: str = Field(pattern="^(TEXAS|PLO4|PLO5)$")
    player_ids: list[str] = Field(min_length=2, max_length=10)
    stacks: list[int] = Field(min_length=2, max_length=10)
    small_blind: int = Field(default=25, ge=1)
    big_blind: int = Field(default=50, ge=2)
    owner_phone: str = Field(default="", max_length=40)
    room_code: str = Field(default="", max_length=100)
    owner_id: str = Field(default="", max_length=100)
    hand_number: int = Field(default=0, ge=0)


class RunoutVote(BaseModel):
    player_id: str = Field(min_length=1, max_length=100)
    runout_count: int = Field(ge=1, le=2)


class PlayerAction(BaseModel):
    player_id: str = Field(min_length=1, max_length=100)
    action: str = Field(pattern="^(fold|check|call|raise|allin)$")
    # PokerKit's raise_to is the player's total contribution on this street,
    # not the incremental amount shown by PokerPro's raise input.
    raise_to: int | None = Field(default=None, ge=1)


def _authorize(key: str | None) -> None:
    if not _API_KEY:
        raise HTTPException(status_code=503, detail="POKERKIT_API_KEY is not configured on the engine")
    if not secrets.compare_digest(key or "", _API_KEY):
        raise HTTPException(status_code=401, detail="Invalid engine API key")


def _connect():
    if not _DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg.connect(_DATABASE_URL, connect_timeout=5)


def _ensure_schema(conn: psycopg.Connection) -> None:
    # Additive-only table; this does not alter or delete any existing app tables.
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {_TABLE} (
            table_id TEXT PRIMARY KEY,
            state BYTEA NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pokerkit_rake_ledger (
            table_id TEXT PRIMARY KEY,
            owner_phone TEXT NOT NULL,
            room_code TEXT NOT NULL,
            owner_id TEXT NOT NULL DEFAULT '',
            hand_number INTEGER NOT NULL,
            variant TEXT NOT NULL,
            gross_pot BIGINT NOT NULL,
            rake BIGINT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS pokerkit_rake_owner_table_idx ON pokerkit_rake_ledger (owner_phone, room_code, created_at)")


def _db_load(conn: psycopg.Connection, table_id: str, *, for_update: bool) -> dict[str, Any] | None:
    suffix = " FOR UPDATE" if for_update else ""
    row = conn.execute(
        f"SELECT state FROM {_TABLE} WHERE table_id = %s{suffix}",
        (table_id,),
    ).fetchone()
    return pickle.loads(bytes(row[0])) if row else None


def _make_game(body: CreateGame) -> dict[str, Any]:
    if len(body.player_ids) != len(body.stacks) or len(set(body.player_ids)) != len(body.player_ids):
        raise HTTPException(status_code=400, detail="Player IDs and stacks must match and be unique")
    if body.variant == "PLO5" and len(body.player_ids) > 8:
        raise HTTPException(status_code=400, detail="PLO5 supports at most 8 players with a standard 52-card deck")
    if any(stack <= 0 for stack in body.stacks):
        raise HTTPException(status_code=400, detail="Every seated player must have a positive stack")
    if body.big_blind <= body.small_blind:
        raise HTTPException(status_code=400, detail="Big blind must exceed small blind")

    automations = (
        Automation.ANTE_POSTING,
        Automation.BET_COLLECTION,
        Automation.BLIND_OR_STRADDLE_POSTING,
        Automation.CARD_BURNING,
        Automation.HOLE_DEALING,
        Automation.BOARD_DEALING,
        # Do not automate RUNOUT_COUNT_SELECTION: cash-game players must vote.
        Automation.HOLE_CARDS_SHOWING_OR_MUCKING,
        Automation.HAND_KILLING,
        Automation.CHIPS_PUSHING,
        Automation.CHIPS_PULLING,
    )
    game_class = _game_class(body.variant)
    state = game_class.create_state(
        automations,
        True,
        0,
        (body.small_blind, body.big_blind),
        body.big_blind,
        tuple(body.stacks),
        len(body.player_ids),
        mode=Mode.CASH_GAME,
        rake=partial(pokerkit_rake, percentage=0.05),
    )
    return {
        "id": secrets.token_urlsafe(18),
        "table_id": body.table_id,
        "variant": body.variant,
        "owner_phone": body.owner_phone,
        "room_code": body.room_code,
        "owner_id": body.owner_id,
        "hand_number": body.hand_number,
        "player_ids": list(body.player_ids),
        "starting_stacks": list(body.stacks),
        "runout_votes": {},
        "state": state,
    }


def _cards(cards: Any) -> list[str]:
    """Serialize PokerKit's human-readable Card values as rank+suit codes.

    The browser and hand evaluator use compact codes (e.g. 9h, 10s).
    PokerKit's str(Card) is descriptive (e.g. 'Nine of Hearts'); returning
    that text caused the UI to split words as if they were card codes.
    """
    ranks = {
        "ace": "A", "a": "A", "king": "K", "k": "K", "queen": "Q", "q": "Q",
        "jack": "J", "j": "J", "ten": "10", "t": "10", "10": "10", "nine": "9", "9": "9",
        "eight": "8", "8": "8", "seven": "7", "7": "7",
        "six": "6", "6": "6", "five": "5", "5": "5",
        "four": "4", "4": "4", "three": "3", "3": "3",
        "two": "2", "2": "2",
    }
    suits = {
        "spades": "s", "spade": "s", "s": "s",
        "hearts": "h", "heart": "h", "h": "h",
        "diamonds": "d", "diamond": "d", "d": "d",
        "clubs": "c", "club": "c", "c": "c",
    }
    result: list[str] = []
    for card in cards or []:
        raw = str(card).strip()
        compact = raw.replace(" ", "")
        if len(compact) in (2, 3) and compact[-1:].lower() in suits and (compact[:-1].upper() in set(ranks.values()) or compact[:-1].upper() == "T"):
            result.append(ranks.get(compact[:-1].lower(), compact[:-1].upper()) + compact[-1].lower())
            continue
        # PokerKit 0.7.9 may stringify cards as "EIGHT OF HEARTS (8h)".
        # Prefer the compact canonical code in parentheses; this is serialization
        # only and does not inspect or change PokerKit game state.
        if raw.endswith(")") and "(" in raw:
            candidate = raw.rsplit("(", 1)[1][:-1].strip().replace(" ", "")
            rank_token = candidate[:-1].lower()
            if len(candidate) in (2, 3) and candidate[-1:].lower() in suits and rank_token in ranks:
                result.append(ranks[rank_token] + candidate[-1].lower())
                continue
        parts = raw.lower().split(" of ")
        if len(parts) != 2 or parts[0].strip() not in ranks or parts[1].strip() not in suits:
            raise ValueError(f"Unrecognised PokerKit card representation: {raw!r}")
        result.append(ranks[parts[0].strip()] + suits[parts[1].strip()])
    return result


def _snapshot(game: dict[str, Any]) -> dict[str, Any]:
    state = game["state"]
    street_index = state.street_index
    street_names = ("preflop", "flop", "turn", "river")
    street = street_names[street_index] if street_index is not None and 0 <= street_index < len(street_names) else None
    boards = [_cards(state.get_board_cards(i)) for i in state.board_indices]
    rake_total = max(0, sum(game["starting_stacks"]) - sum(int(x) for x in state.stacks)) if not state.status else 0
    push_operations = [operation for operation in state.operations if operation.__class__.__name__ == "ChipsPushing"]
    net_pushed = sum(sum(int(x) for x in operation.amounts) for operation in push_operations)
    gross_pot = net_pushed + rake_total if not state.status else int(state.total_pot_amount)
    pot_distributions = [
        {"pot_index": int(operation.pot_index), "awards": [int(x) for x in operation.amounts], "net_amount": sum(int(x) for x in operation.amounts)}
        for operation in push_operations
    ]
    runout_selectors = list(getattr(state, "runout_count_selector_indices", []))
    runout_selection_flag = getattr(state, "runout_count_selection_flag", True)
    return {
        "game_id": game["id"],
        "table_id": game["table_id"],
        "variant": game["variant"],
        "player_ids": list(game["player_ids"]),
        "stacks": [int(x) for x in state.stacks],
        "bets": [int(x) for x in state.bets],
        "holes": [_cards(cards) for cards in state.hole_cards],
        "boards": boards,
        "board": boards[0] if boards else [],
        "runout_count": getattr(state, "runout_count", None),
        "runout_count_selection_pending": not runout_selection_flag and bool(runout_selectors),
        "runout_selector_ids": [
            game["player_ids"][i]
            for i in runout_selectors
            if game.get("runout_votes", {}).get(game["player_ids"][i]) is None
        ],
        "board_count": int(state.board_count),
        "pot": int(state.total_pot_amount) if state.status else 0,
        "gross_pot": int(gross_pot),
        "rake_total": int(rake_total),
        "pot_distributions": pot_distributions,
        "side_pots": [int(x) for x in state.pot_amounts] if state.status else [],
        "actor_index": state.actor_index,
        "statuses": [bool(x) for x in state.statuses],
        "street": street,
        "status": bool(state.status),
        "min_raise_to": getattr(state, "min_completion_betting_or_raising_to_amount", None),
        "max_raise_to": getattr(state, "max_completion_betting_or_raising_to_amount", None),
        "payoffs": [int(x) for x in getattr(state, "payoffs", [])],
        "engine": "PokerKit 0.7.9",
    }


def _record_completed_hand_rake(conn: psycopg.Connection, game: dict[str, Any]) -> None:
    """Write one immutable owner-linked rake row in the same transaction as hand state."""
    owner_phone = str(game.get("owner_phone") or "").strip()
    room_code = str(game.get("room_code") or "").strip()
    if not owner_phone or not room_code:
        raise RuntimeError("Owner and table metadata are required before recording rake")
    snapshot = _snapshot(game)
    conn.execute(
        """
        INSERT INTO pokerkit_rake_ledger
            (table_id, owner_phone, room_code, owner_id, hand_number, variant, gross_pot, rake)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (table_id) DO NOTHING
        """,
        (game["table_id"], owner_phone, room_code, str(game.get("owner_id") or ""),
         int(game.get("hand_number") or 0), game["variant"],
         int(snapshot.get("gross_pot") or 0), int(snapshot.get("rake_total") or 0)),
    )


def _game_class(variant: str):
    if variant == "TEXAS":
        return NoLimitTexasHoldem
    if variant == "PLO4":
        return PotLimitOmahaHoldem
    if variant == "PLO5":
        return PotLimitOmahaFiveCardHoldem
    raise HTTPException(status_code=400, detail="Unsupported poker variant")


def _apply_player_action(game: dict[str, Any], body: PlayerAction) -> dict[str, Any]:
    if not game["state"].status:
        raise HTTPException(status_code=409, detail="This PokerKit hand is already complete")
    if body.player_id not in game["player_ids"]:
        raise HTTPException(status_code=403, detail="Player is not seated at this table")

    state = game["state"]
    expected_index = state.actor_index
    if expected_index is None or game["player_ids"][expected_index] != body.player_id:
        raise HTTPException(status_code=409, detail="It is not this player's turn")

    try:
        if body.action == "fold":
            state.fold()
        elif body.action in ("check", "call"):
            outstanding = max(0, max(state.bets) - int(state.bets[expected_index]))
            if body.action == "check" and outstanding:
                raise HTTPException(status_code=422, detail="Cannot check while facing a bet")
            state.check_or_call()
        elif body.action == "raise":
            if body.raise_to is None:
                raise HTTPException(status_code=400, detail="raise_to is required")
            state.complete_bet_or_raise_to(body.raise_to)
        elif body.action == "allin":
            # In pot-limit Omaha, an all-in raise above the pot limit is illegal.
            # A short all-in call is still handled by check_or_call.
            player_stack = int(state.stacks[expected_index])
            call_amount = max(0, max(state.bets) - int(state.bets[expected_index]))
            max_raise_to = state.max_completion_betting_or_raising_to_amount
            if player_stack <= call_amount or max_raise_to is None:
                state.check_or_call()
            else:
                all_in_to = int(state.bets[expected_index]) + player_stack
                if all_in_to > int(max_raise_to):
                    raise HTTPException(
                        status_code=422,
                        detail="That all-in exceeds the pot limit. Use a pot-sized raise instead.",
                    )
                state.complete_bet_or_raise_to(all_in_to)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"PokerKit rejected action: {exc}") from exc

    return _snapshot(game)


@app.on_event("startup")
def initialize_persistence() -> None:
    if _DATABASE_URL:
        with _connect() as conn:
            _ensure_schema(conn)


@app.get("/rake-ledger")
def get_rake_ledger(
    owner_phone: str,
    room_code: str | None = None,
    x_engine_key: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize(x_engine_key)
    if not _DATABASE_URL:
        raise HTTPException(status_code=503, detail="PostgreSQL rake ledger is not configured")
    with _connect() as conn:
        _ensure_schema(conn)
        if room_code:
            rows = conn.execute(
                "SELECT table_id, hand_number, variant, gross_pot, rake, created_at FROM pokerkit_rake_ledger WHERE owner_phone = %s AND room_code = %s ORDER BY hand_number, created_at",
                (owner_phone, room_code),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT table_id, hand_number, variant, gross_pot, rake, created_at FROM pokerkit_rake_ledger WHERE owner_phone = %s ORDER BY created_at, hand_number",
                (owner_phone,),
            ).fetchall()
    entries = [{"handId": row[0], "hand": int(row[1]), "variant": row[2], "pot": int(row[3]), "rake": int(row[4]), "at": row[5].isoformat()} for row in rows]
    return {"ownerPhone": owner_phone, "roomCode": room_code, "handCount": len(entries), "total": sum(item["rake"] for item in entries), "entries": entries, "source": "postgres"}


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "service": "pokerkit-engine",
        "version": "0.3.0",
        "persistence": "postgres" if _DATABASE_URL else "in-memory (development only)",
    }


@app.get("/capabilities")
def capabilities() -> dict[str, Any]:
    return {
        "engine": "PokerKit 0.7.9",
        "variants": {
            "TEXAS": {"class": "NoLimitTexasHoldem", "hole_cards": 2, "betting": "no-limit", "max_players": 10},
            "PLO4": {"class": "PotLimitOmahaHoldem", "hole_cards": 4, "betting": "pot-limit", "max_players": 10},
            "PLO5": {
                "class": "PotLimitOmahaFiveCardHoldem",
                "hole_cards": 5,
                "betting": "pot-limit",
                "status": "experimental; must pass PLO5-specific evaluation tests",
                "max_players": 8,
            },
        },
        "automatic_operations": [
            "hole dealing",
            "burn cards and board dealing",
            "bet collection",
            "showdown, hand killing and chip distribution",
        ],
        "production_ready": False,
        "persistence": "postgres" if _DATABASE_URL else "in-memory only",
    }


@app.post("/games")
def create_game(body: CreateGame, x_engine_key: str | None = Header(default=None)) -> dict[str, Any]:
    _authorize(x_engine_key)
    with _lock:
        game = _make_game(body)
        if _DATABASE_URL:
            with _connect() as conn:
                _ensure_schema(conn)
                if conn.execute(f"SELECT 1 FROM {_TABLE} WHERE table_id = %s", (body.table_id,)).fetchone():
                    raise HTTPException(status_code=409, detail="A PokerKit game already exists for this table")
                conn.execute(
                    f"INSERT INTO {_TABLE} (table_id, state) VALUES (%s, %s)",
                    (body.table_id, pickle.dumps(game, protocol=pickle.HIGHEST_PROTOCOL)),
                )
        else:
            if body.table_id in _games:
                raise HTTPException(status_code=409, detail="A PokerKit game already exists for this table")
            _games[body.table_id] = game
        _games[body.table_id] = game
        return _snapshot(game)


@app.get("/games/{table_id}")
def get_game(table_id: str, x_engine_key: str | None = Header(default=None)) -> dict[str, Any]:
    _authorize(x_engine_key)
    with _lock:
        if _DATABASE_URL:
            with _connect() as conn:
                _ensure_schema(conn)
                game = _db_load(conn, table_id, for_update=False)
        else:
            game = _games.get(table_id)
        if not game:
            raise HTTPException(status_code=404, detail="PokerKit game not found")
        return _snapshot(game)


@app.post("/games/{table_id}/actions")
def player_action(
    table_id: str,
    body: PlayerAction,
    x_engine_key: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize(x_engine_key)
    with _lock:
        if _DATABASE_URL:
            with _connect() as conn:
                _ensure_schema(conn)
                game = _db_load(conn, table_id, for_update=True)
                if not game:
                    raise HTTPException(status_code=404, detail="PokerKit game not found")
                was_active = bool(game["state"].status)
                result = _apply_player_action(game, body)
                if was_active and not game["state"].status:
                    _record_completed_hand_rake(conn, game)
                conn.execute(
                    f"UPDATE {_TABLE} SET state = %s, updated_at = NOW() WHERE table_id = %s",
                    (pickle.dumps(game, protocol=pickle.HIGHEST_PROTOCOL), table_id),
                )
                _games[table_id] = game
                return result
        game = _games.get(table_id)
        if not game:
            raise HTTPException(status_code=404, detail="PokerKit game not found")
        return _apply_player_action(game, body)



@app.post("/games/{table_id}/runout-votes")
def runout_vote(table_id: str, body: RunoutVote, x_engine_key: str | None = Header(default=None)) -> dict[str, Any]:
    _authorize(x_engine_key)
    with _lock:
        if _DATABASE_URL:
            with _connect() as conn:
                _ensure_schema(conn)
                game = _db_load(conn, table_id, for_update=True)
                if not game:
                    raise HTTPException(status_code=404, detail="PokerKit game not found")
                result = _apply_runout_vote(game, body)
                conn.execute(f"UPDATE {_TABLE} SET state = %s, updated_at = NOW() WHERE table_id = %s",
                             (pickle.dumps(game, protocol=pickle.HIGHEST_PROTOCOL), table_id))
                _games[table_id] = game
                return result
        game = _games.get(table_id)
        if not game:
            raise HTTPException(status_code=404, detail="PokerKit game not found")
        return _apply_runout_vote(game, body)


def _apply_runout_vote(game: dict[str, Any], body: RunoutVote) -> dict[str, Any]:
    state = game["state"]
    if not state.status:
        raise HTTPException(status_code=409, detail="The hand has already completed.")
    if body.player_id not in game["player_ids"]:
        raise HTTPException(status_code=403, detail="Player is not part of this hand.")
    player_index = game["player_ids"].index(body.player_id)
    pending_indices = list(state.runout_count_selector_indices)
    if player_index not in pending_indices:
        raise HTTPException(status_code=409, detail="This player cannot vote on runouts now.")

    votes = game.setdefault("runout_votes", {})
    if body.player_id in votes:
        raise HTTPException(status_code=409, detail="This player has already voted on runouts.")
    votes[body.player_id] = body.runout_count

    # PokerKit 0.7.9 has a positional-argument defect in both
    # can_select_runout_count() and select_runout_count() when player_index is
    # supplied. Queue all eligible votes, then apply them in PokerKit's own
    # selector order using its no-index form.
    if len(votes) == len(pending_indices):
        try:
            for selector_index in pending_indices:
                selector_id = game["player_ids"][selector_index]
                state.select_runout_count(votes[selector_id])
            game["runout_votes"] = {}
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"PokerKit rejected runout votes: {exc}") from exc
    return _snapshot(game)


@app.delete("/games/{table_id}")
def delete_game(table_id: str, x_engine_key: str | None = Header(default=None)) -> dict[str, Any]:
    _authorize(x_engine_key)
    with _lock:
        if _DATABASE_URL:
            with _connect() as conn:
                _ensure_schema(conn)
                cursor = conn.execute(f"DELETE FROM {_TABLE} WHERE table_id = %s", (table_id,))
                removed = cursor.rowcount > 0
        else:
            removed = _games.pop(table_id, None) is not None
        _games.pop(table_id, None)
        return {"deleted": removed, "table_id": table_id}
