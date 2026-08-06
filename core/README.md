# core

Execution spine for ArbitraX.

## Modules

- `alpaca_broker.py` — Alpaca paper REST (account, positions, orders, cancel-all)
- `oms.py` — Intent → inventory clamp → risk → submit → fill ledger + TP/SL brackets + flatten-all kill switch
- `executor.py` — Runs strategies from the MD bus and routes executable signals through OMS
- `engine_core.py` — Orchestrates Patricia + risk + executor
- `router.py` — Legacy CCXT router (unused by live Alpaca path)
- `token_bucket_limiter.py` — Rate limiter utility

## Position / bracket invariants

- Sells are clamped to owned qty (local ledger ∪ venue positions); naked sells rejected
- Buys attach default TP/SL (`ARBITRAX_DEFAULT_TP_PCT` / `ARBITRAX_DEFAULT_SL_PCT`)
- Bracket monitor thread evaluates mids independently of strategy cycles
- Kill switch cancels open orders **and** market-flattens all inventory

## Live orders

Set `ARBITRAX_LIVE_ORDERS=1` in `.env`. Risk caps via `ARBITRAX_MAX_*` env vars.
