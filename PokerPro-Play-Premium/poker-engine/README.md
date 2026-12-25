# PokerKit engine service

Python 3.11+ FastAPI service for PokerPro's poker rules and hand state. Node.js
continues to own login, player identity, club membership, seats and Socket.IO.

## Local run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export POKERKIT_API_KEY="use-a-long-random-secret"
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Internal endpoints

- `GET /health`
- `GET /capabilities`
- `POST /games`
- `POST /games/{table_id}/actions`

All game mutation endpoints require the `x-engine-key` header. The engine
refuses game creation if its `POKERKIT_API_KEY` is not configured.

## Engine behavior

PokerKit owns the betting state, legal actor order, stacks, bets, hole cards,
board, automatic street dealing, bet collection, showdown and chip
distribution. A 5% rake is applied by PokerKit to each main/side pot. The Node
adapter must send a player's action to this service
before broadcasting the new table state. A PokerKit snapshot includes each
player's private cards; Node must continue filtering those cards so a player
only receives their own.

Texas Hold'em is configured as no-limit. PLO4 and PLO5 are configured as
pot-limit Omaha. PLO5 uses a dedicated five-hole-card Omaha hand class; it is
not considered production-verified until the PLO5 evaluation and complete
hand tests pass in CI.

## Not production-ready yet

- State is currently held in process memory and is lost on service restart.
  Persistent recovery and multi-instance coordination are required.
- The Node Socket.IO adapter still needs to route every gameplay path
  (normal actions, leave/disconnect folds, table close, reconnect and chip
  updates) through PokerKit before this service can be enabled for players.
- Integration tests must run successfully against the pinned PokerKit version.
- No Render service or production environment variables are configured by
  this change. Do not enable `POKERKIT_ENABLED` in production until the above
  conditions are met.
