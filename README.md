# OAuth Integration Dashboard

A self-contained full-stack demo of an OAuth-backed integration workflow.

The project keeps everything reviewable in one repository: OAuth start/callback handling, token refresh, manual sync execution, webhook signature validation, operational logs, and a small dashboard UI. The provider is embedded on purpose so the flow can be reviewed without external accounts, secrets, or third-party setup.

## What this repo demonstrates

- FastAPI app factory with thin route handlers and service/repository separation
- OAuth authorization-code flow with state, client, and redirect-uri binding
- access-token expiry handling with refresh-token rotation
- manual sync execution with persisted logs and snapshots
- signed webhook intake with duplicate protection at the database boundary
- a small vanilla JavaScript UI that stays read-only until the operator provides credentials
- packaged static assets, schema files, and a wheel smoke-test path

## Stack

- FastAPI
- SQLite
- Vanilla JavaScript
- HTML + CSS
- Pytest
- Ruff

## Project structure

```text
.
├── .github/workflows/ci.yml
├── app.py
├── backend/
│   ├── config.py
│   ├── db.py
│   ├── dependencies.py
│   ├── main.py
│   ├── repositories.py
│   ├── routes/
│   ├── schema.sql
│   ├── schemas.py
│   ├── security.py
│   ├── services/
│   ├── static/
│   └── utils.py
├── data/
├── tests/
├── Dockerfile
├── Makefile
├── pyproject.toml
├── requirements.txt
└── requirements-dev.txt
```

## Local setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app:app --reload --port 8002
```

Open `http://127.0.0.1:8002`.

The example `.env` starts with an empty dashboard. Use the built-in MockHub provider to connect a demo account, run a sync, and submit signed webhook payloads.

## Demo credentials

Write operations require operator credentials, and the webhook tester requires the shared secret.

By default, the example `.env` contains:

- operator username: `demo-operator`
- operator password: `change-me-before-deploy`
- webhook secret: `change-me-before-deploy`

## Demo flow

1. Open the dashboard.
2. Enter the operator credentials in the **Operator access** panel.
3. Click **Connect MockHub** to start the OAuth flow.
4. Approve access in the built-in provider screen.
5. Run a manual sync.
6. Paste a webhook payload, enter the webhook secret, and submit it.
7. Use **Reset demo** to clear local state.

## Main endpoints

- `GET /api/health` — liveness check
- `GET /api/config` — public runtime metadata used by the UI
- `GET /api/integrations` — dashboard payload
- `POST /api/oauth/start` — protected OAuth flow entrypoint
- `GET /oauth/callback` — OAuth callback
- `POST /api/integrations/{id}/sync` — protected manual sync
- `GET /api/integrations/{id}/snapshots` — inspect saved sync snapshots
- `POST /api/webhooks/mock-service` — HMAC-signed webhook intake
- `POST /api/demo/reset` — protected local reset

## Development checks

`requirements-dev.txt` includes the tooling used by both local development and CI.

```bash
pytest
ruff check .
python -m build
```

## Package smoke test

```bash
python -m pip install dist/*.whl
python -c "from app import app; print(app.title)"
```

## Security and demo trade-offs

This is still a demo project, not a production SaaS or a real third-party integration.

Handled in this repository:

- OAuth state/code integrity checks
- duplicate webhook protection at the database boundary
- explicit auth/signature requirements on mutating endpoints
- transactional SQLite access with foreign keys and WAL mode
- packaged static assets and schema so the wheel can start outside the source tree

Out of scope for this demo:

- tenant-aware auth and authorization
- encrypted secret storage
- background job orchestration
- observability beyond persisted logs and tables
- real provider-specific edge cases and transport retries
