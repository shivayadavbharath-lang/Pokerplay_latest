# PokerKit engine service

Python 3.11+ FastAPI service for PokerPro's poker rules and hand state. Node.js
continues to own login, player identity, club membership, seats and Socket.IO.

## Persistence

Set `DATABASE_URL` on the Python engine service to the connection string for
the existing Render PostgreSQL database. The engine creates only an additive
`pokerkit_games` table; it does not alter or delete the existing application
tables. Each action loads the current hand under a PostgreSQL row lock and
writes the updated PokerKit state in the same transaction, so restarts and
multiple engine instances do not silently reset a hand. State is stored as
Python pickle bytes; only the trusted engine service should have write access
to this table/database. Without `DATABASE_URL`, the service falls back to
in-memory development mode and is not suitable for live play.

## Local run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export POKERKIT_API_KEY="use-a-long-random-secret"
# Optional for local in-memory testing; required for durable production state:
export DATABASE_URL="postgresql://..."
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Internal endpoints

- `GET /health`
- `GET /capabilities`
- `POST /games`
- `POST /games/{table_id}/actions`

All game mutation endpoints require the `x-engine-key` header. The engine
refuses game creation if its `POKERKIT_API_KEY` is not configured.

## Render service configuration

Create a separate Python web service from this repository and branch
`pokerkit-integration` with:

- Root directory: `PokerPro-Play-Premium/poker-engine`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`
- Engine environment variables: `POKERKIT_API_KEY` and `DATABASE_URL`

On the Node service, set `POKERKIT_ENGINE_URL` to the Python service URL and
the same `POKERKIT_API_KEY`. Only set `POKERKIT_ENABLED=true` after the
staging Node service has passed end-to-end testing. Keep the production Node
service on its existing branch until then.

Use the existing Render PostgreSQL External Database URL for `DATABASE_URL`;
the engine only creates its own `pokerkit_games` table. The current free
PostgreSQL instance has a scheduled expiry, so it must be renewed or upgraded
before a production launch.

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

- PostgreSQL persistence is implemented but is only active when
  `DATABASE_URL` is configured on the engine service.
- The Node Socket.IO adapter still needs to route every gameplay path
  (normal actions, leave/disconnect folds, table close, reconnect and chip
  updates) through PokerKit before this service can be enabled for players.
- Integration tests must run successfully against the pinned PokerKit version.
- No Render service or production environment variables are configured by
  this change. Do not enable `POKERKIT_ENABLED` in production until the above
  conditions are met.
