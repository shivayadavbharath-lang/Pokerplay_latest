# PokerKit engine service

Separate Python 3.11+ service for the PokerPro Node.js application.

## Local run
```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Endpoints
- `GET /health`
- `GET /capabilities`
- `POST /games`
- `POST /games/{table_id}/actions`

Set `POKERKIT_API_KEY` on the engine and Node service to protect the internal API.

## Important limitations in this first connection
- Game state is held in process memory; it is not yet persisted/recoverable after restart.
- Street dealing, reconnect recovery, side-pot/report reconciliation and complete UI action mapping still need implementation and tests.
- PLO5 uses a custom five-card Omaha subclass and is explicitly marked as requiring validation.
- Do not route production tables to this service until the full integration and variant tests pass.
