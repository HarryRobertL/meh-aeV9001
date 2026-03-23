# ArbitraX

Production-oriented AI trading platform adapter and dashboard integration.

ArbitraX combines a Python trading runtime, a hardened FastAPI adapter, and a React frontend for real-time visibility and operational control of multi-strategy trading execution.

## Why this repo exists

This repository turns the engine + UI into one end-to-end, testable system:

- Thin FastAPI adapter over the engine for UI-friendly contracts
- Durable persistence for events, trades, strategy state, and lifecycle
- Authenticated REST + websocket streaming with scoped API keys
- Risk policy controls and kill-switch enforcement
- Observability + SLO endpoints for production operations

## Architecture Diagram

```mermaid
flowchart LR
  UI[React UI\nVite + React Query] -->|REST + WS| API[FastAPI Adapter]
  API --> RT[EngineRuntime\norchestration + event normalization]
  RT --> CORE[EngineCore\nstrategy execution loop]
  RT --> DB[(PostgreSQL / SQLite)]
  CORE --> LOGS[Structured logs]
  LOGS --> RT
  API --> OBS[Observability endpoints\n/health /observability/*]
  API --> RISK[Risk policy\nkill switch / circuit breakers]
  RISK --> RT
  DB --> OBS
```

Detailed system docs are in `docs/ARCHITECTURE.md`.

## Tech Stack

- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, Alembic, Uvicorn
- **Frontend**: React, TypeScript, Vite, React Query, Tailwind/shadcn
- **Data**: PostgreSQL (recommended), SQLite (local fallback)
- **Testing**: Pytest (backend), Vitest + Testing Library (frontend)
- **Ops**: Structured JSON logging, Prometheus-style metrics endpoint

## Screenshots

Dashboard:

![ArbitraX Dashboard](docs/screenshots/dashboard.png)

Strategies:

![ArbitraX Strategies](docs/screenshots/strategies.png)

## Demo Link

- Local demo (recommended): `http://127.0.0.1:5173`
- Backend API: `http://127.0.0.1:8000`

If you want a public demo URL, deploy the frontend and backend with the runbook in `docs/PRODUCTION_HARDENING_RUNBOOK.md`.

## Local Setup

### 1) Clone and install

```bash
git clone https://github.com/HarryRobertL/ArbitraX.git
cd ArbitraX
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd arbitrax-patricia-ui-main
npm install
cd ..
```

### 2) Configure environment

- Copy backend env: `cp env.example .env`
- Copy frontend env: `cp arbitrax-patricia-ui-main/env.example arbitrax-patricia-ui-main/.env`
- Optional strategy credentials template: `cp config/credentials.example.env config/credentials.env`

### 3) Run migrations

```bash
source .venv/bin/activate
alembic upgrade head
```

For an existing pre-Alembic DB already created via `create_all`, stamp baseline first:

```bash
alembic stamp head
```

### 4) Start backend

```bash
source .venv/bin/activate
uvicorn api.app:app --host 127.0.0.1 --port 8000
```

### 5) Start frontend

```bash
cd arbitrax-patricia-ui-main
npm run dev -- --host 127.0.0.1 --port 5173
```

## Environment Files

- Root example: `env.example`
- Frontend example: `arbitrax-patricia-ui-main/env.example`
- Credentials template: `config/credentials.example.env`

No real secrets should be committed.

## Tests

Backend:

```bash
source .venv/bin/activate
python -m pytest tests/test_api_integration.py -q
```

Frontend:

```bash
cd arbitrax-patricia-ui-main
npm run test:run
npm run build
```

## Commit History

This repo currently contains a bootstrap import plus production-hardening passes. Going forward, follow small, thematic commits:

- `feat(api): ...`
- `feat(runtime): ...`
- `fix(ws): ...`
- `docs(readme): ...`
- `test(integration): ...`

## What I built personally

This delivery includes direct implementation of:

- FastAPI adapter endpoints for engine status/trades/patricia/strategy controls
- Websocket event stream with replay cursor semantics
- SQLAlchemy persistence layer and Alembic baseline migration scaffolding
- Scoped auth model with key rotation support and admin key inspection endpoint
- Runtime risk controls (limits, automatic halts, manual kill switch)
- Observability stack endpoints (`/health`, `/observability/slo`, `/observability/metrics`)
- Backend integration tests and frontend hook-level integration tests
- Production hardening runbook and architecture documentation

## Documentation Index

- `docs/ARCHITECTURE.md`
- `docs/PRODUCTION_HARDENING_RUNBOOK.md`
- `tests/README.md`
