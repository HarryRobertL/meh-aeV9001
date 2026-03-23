# ArbitraX Adapter Production Hardening Runbook

## 1) Database migrations and versioning (Alembic)

- Install dependencies: `pip install -r requirements.txt`
- Configure DB URL with `ARBITRAX_DATABASE_URL` (PostgreSQL recommended in production)
- Apply migrations:
  - `alembic upgrade head`
- Create future migrations:
  - `alembic revision --autogenerate -m "describe change"`

## 2) Auth key rotation and scoped roles

Set `ARBITRAX_API_KEYS_JSON` with overlapping active keys during rotation:

```json
[
  {"key_id":"key-2026-03","token":"old-token","roles":["operator"],"active":true},
  {"key_id":"key-2026-04","token":"new-token","roles":["operator"],"active":true,"expires_at":"2026-06-01T00:00:00Z"}
]
```

Role scopes are enforced server-side:
- `viewer`: read-only + websocket + health + observability read
- `trader`: engine control + strategy write
- `operator`: trader + risk policy + admin read
- `admin`: all scopes

Validation endpoint:
- `GET /admin/auth/keys` (requires `admin:read`)

## 3) Risk limits, circuit breakers, kill switch

Runtime-enforced controls:
- Max open trades
- Max daily loss
- Max notional per trade
- Warning threshold auto-halt
- Manual and automatic kill switch

Endpoints:
- `GET /risk/policy`
- `PATCH /risk/policy`
- `POST /risk/kill-switch/engage?reason=...`
- `POST /risk/kill-switch/release?reason=...`

Default env knobs:
- `ARBITRAX_RISK_MAX_OPEN_TRADES`
- `ARBITRAX_RISK_MAX_DAILY_LOSS`
- `ARBITRAX_RISK_MAX_NOTIONAL_PER_TRADE`
- `ARBITRAX_RISK_MAX_WARNINGS_BEFORE_HALT`

## 4) Observability and SLOs

Endpoints:
- `GET /health`
- `GET /observability/slo`
- `GET /observability/metrics` (Prometheus exposition format)

SLO env knobs:
- `ARBITRAX_SLO_ERROR_BUDGET_PERCENT`
- `ARBITRAX_SLO_P95_LATENCY_MS`

Dashboard starter panels:
- Engine running (`arbitrax_engine_running`)
- Engine health (`arbitrax_engine_health`)
- Open trades (`arbitrax_engine_open_trades`)
- Realized PnL (`arbitrax_engine_realized_pnl`)
- Kill switch state (`arbitrax_kill_switch_enabled`)
- Request p95 (`arbitrax_slo_p95_latency_ms`)
- 5xx error rate (`arbitrax_slo_error_rate_percent`)

## 5) Deployment hardening

DB pool tuning env vars:
- `ARBITRAX_DB_POOL_SIZE`
- `ARBITRAX_DB_MAX_OVERFLOW`
- `ARBITRAX_DB_POOL_RECYCLE_SECONDS`
- `ARBITRAX_DB_POOL_TIMEOUT_SECONDS`

Retry behavior:
- `ARBITRAX_DB_RETRY_ATTEMPTS`
- `ARBITRAX_DB_RETRY_BACKOFF_MS`

Failover strategy:
- Use managed PostgreSQL with HA + automated backups
- Run adapter in at least 2 instances behind a load balancer
- Keep API keys in a secret manager and rotate quarterly or after incidents

## 6) Load/chaos and release gates

Pre-release smoke:
- `.venv/bin/python -m pytest tests/test_api_integration.py -q`
- `npm run test:run`
- `npm run build`

Load test recommendation (k6/Locust):
- 200 concurrent users
- 95th percentile latency under SLO target
- 5xx error rate under error budget

Chaos test recommendation:
- Kill one adapter instance during websocket activity
- Restart DB primary to test retry/failover behavior
- Verify no unauthorized access during key rotation window

Release gate:
- Migrations apply cleanly
- No failing integration tests
- SLO endpoint healthy over burn-in window
- Kill switch can be engaged/released successfully
