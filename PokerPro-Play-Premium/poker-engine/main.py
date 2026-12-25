"""PokerKit engine API for PokerPro-Play.

This service is deliberately separate from the Node.js lobby/socket server.
The Node server remains authoritative for accounts, seats and table membership;
this service owns poker rules/state once a table is migrated to it.
"""
from __future__ import annotations

import os
import secrets
import threading
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from pokerkit import Automation, Mode, NoLimitTexasHoldem, PotLimitOmahaHoldem

app = FastAPI(title="PokerPro PokerKit Engine", version="0.1.0")
_games: dict[str, dict[str, Any]] = {}
_lock = threading.RLock()
_API_KEY = os.getenv("POKERKIT_API_KEY", "")


class CreateGame(BaseModel):
    table_id: str = Field(min_length=1, max_length=100)
    variant: str = Field(pattern="^(TEXAS|PLO4|PLO5)$")
    player_ids: list[str] = Field(min_length=2, max_length=10)
    stacks: list[int] = Field(min_length=2, max_length=10)
    small_blind: int = Field(default=25, ge=1)
    big_blind: int = Field(default=50, ge=2)


class PlayerAction(BaseModel):
    player_id: str
    action: str = Field(pattern="^(fold|check|call|raise|allin)$")
    raise_to: int | None = Field(default=None, ge=1)


def _authorize(key: str | None) -> None:
    if _API_KEY and not secrets.compare_digest(key or "", _API_KEY):
        raise HTTPException(status_code=401, detail="Invalid engine API key")


def _snapshot(game: dict[str, Any]) -> dict[str, Any]:
    state = game["state"]
    def safe(name: str, default: Any = None) -> Any:
        value = getattr(state, name, default)
        try:
            return [str(x) for x in value] if value is not None else default
        except TypeError:
            return value
    return {
        "game_id": game["id"],
        "table_id": game["table_id"],
        "variant": game["variant"],
        "player_ids": game["player_ids"],
        "stacks": [int(x) for x in state.stacks],
        "pot": int(getattr(state, "pot", 0) or 0),
        "board": safe("board_cards", []),
        "street": str(getattr(state, "street", "unknown")),
        "actor_index": getattr(state, "actor_index", None),
        "status": bool(getattr(state, "status", True)),
        "engine": "PokerKit 0.7.9",
    }


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "service": "pokerkit-engine", "version": "0.1.0"}


@app.get("/capabilities")
def capabilities() -> dict[str, Any]:
    return {
        "engine": "PokerKit 0.7.9",
        "variants": {
            "TEXAS": {"class": "NoLimitTexasHoldem", "hole_cards": 2, "status": "supported"},
            "PLO4": {"class": "PotLimitOmahaHoldem", "hole_cards": 4, "status": "supported"},
            "PLO5": {"class": "custom five-card Omaha variant", "hole_cards": 5, "status": "requires validation"},
        },
        "production_ready": False,
    }


@app.post("/games")
def create_game(body: CreateGame, x_engine_key: str | None = Header(default=None)) -> dict[str, Any]:
    _authorize(x_engine_key)
    if len(body.player_ids) != len(body.stacks) or len(set(body.player_ids)) != len(body.player_ids):
        raise HTTPException(status_code=400, detail="Player IDs and stacks must match and be unique")
    if any(stack <= 0 for stack in body.stacks):
        raise HTTPException(status_code=400, detail="Every seated player must have a positive stack")
    if body.big_blind <= body.small_blind:
        raise HTTPException(status_code=400, detail="Big blind must exceed small blind")

    # PokerKit's documented Omaha mixin defaults to four hole cards. The
    # five-card subclass is isolated here and must pass dedicated rule tests
    # before PLO5 is enabled for real tables.
    if body.variant == "PLO5":
        class PotLimitOmahaFiveCardHoldem(PotLimitOmahaHoldem):
            hole_dealing_count = 5
        game_class = PotLimitOmahaFiveCardHoldem
        hole_count = 5
    elif body.variant == "PLO4":
        game_class, hole_count = PotLimitOmahaHoldem, 4
    else:
        game_class, hole_count = NoLimitTexasHoldem, 2

    automations = (
        Automation.ANTE_POSTING,
        Automation.BET_COLLECTION,
        Automation.BLIND_OR_STRADDLE_POSTING,
        Automation.HOLE_CARDS_SHOWING_OR_MUCKING,
        Automation.HAND_KILLING,
        Automation.CHIPS_PUSHING,
        Automation.CHIPS_PULLING,
    )
    with _lock:
        if body.table_id in _games:
            raise HTTPException(status_code=409, detail="A PokerKit game already exists for this table")
        state = game_class.create_state(
            automations,
            True,
            0,
            (body.small_blind, body.big_blind),
            body.big_blind,
            tuple(body.stacks),
            len(body.player_ids),
            mode=Mode.CASH_GAME,
        )
        for _ in body.player_ids:
            state.deal_hole("??" * hole_count)
        game = {
            "id": secrets.token_urlsafe(18),
            "table_id": body.table_id,
            "variant": body.variant,
            "player_ids": body.player_ids,
            "state": state,
        }
        _games[body.table_id] = game
        return _snapshot(game)


@app.post("/games/{table_id}/actions")
def player_action(
    table_id: str,
    body: PlayerAction,
    x_engine_key: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize(x_engine_key)
    with _lock:
        game = _games.get(table_id)
        if not game:
            raise HTTPException(status_code=404, detail="PokerKit game not found")
        if body.player_id not in game["player_ids"]:
            raise HTTPException(status_code=403, detail="Player is not seated at this table")
        state = game["state"]
        expected_index = getattr(state, "actor_index", None)
        if expected_index is not None and game["player_ids"][expected_index] != body.player_id:
            raise HTTPException(status_code=409, detail="It is not this player's turn")
        try:
            if body.action == "fold":
                state.fold()
            elif body.action in ("check", "call"):
                state.check_or_call()
            elif body.action == "raise":
                if body.raise_to is None:
                    raise HTTPException(status_code=400, detail="raise_to is required")
                state.complete_bet_or_raise_to(body.raise_to)
            elif body.action == "allin":
                state.complete_bet_or_raise_to()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"PokerKit rejected action: {exc}") from exc
        return _snapshot(game)
