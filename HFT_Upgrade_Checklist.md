
# ArbitraX HFT Engine Readiness — Checklist

## ✅ CURRENTLY IMPLEMENTED

- ✅ Token Bucket Rate Limiter (Coinbase-style)
- ✅ Modular core architecture (`/core/`)
- ✅ Unit + strategy test coverage (`/tests/`)
- ✅ Multi-user + multi-exchange safe execution
- ✅ Central limiter config via `config/rate_limiter_config.json`
- ✅ Alpaca crypto MD bus + FinBERT singleton
- ✅ Alpaca paper OMS (submit / fill poll / reconcile / kill-switch cancel-all)

---

## ❌ MISSING FEATURES FOR FULL HFT READINESS

| Component                                       | Required for True HFT | Status       | Plan                             |
|------------------------------------------------|------------------------|--------------|----------------------------------|
| **Async/event-driven order flow**              | ✅                      | ❌ Not done   | Rewrite executor/router in `asyncio` |
| **Execution queues per strategy/exchange**     | ✅                      | ❌ Not done   | Add Patricia or shared queue logic |
| **Latency-optimized sockets (websockets)**     | ✅                      | ✅ Done       | Alpaca crypto WS bus in `data/collector.py` |
| **FinBERT / model singleton**                  | ✅                      | ✅ Done       | `ai_layer/finbert_worker.py` loads once at bootstrap |
| **Realtime PnL + slippage feedback**           | ✅                      | ❌ Not done   | Build performance monitor module |
| **Microsecond timers (ultra-low latency)**     | Advanced               | ❌ Not done   | Optional (for colocated systems) |

---

## 🧼 CLEANUP SUGGESTIONS

**Can Remove:**
- `/tests/test_rate_limiter.py` ✅
- `/tests/test_strategy_execution.py` ✅
- Any `*_tokenbucket.py` now merged into `/core/` ✅

**Already Clean:**
- `/core/` ✅
- `/config/` ✅
- `/strategies/backtest` + `/strategies/live` ✅
- `/utils/` (logger, risk, connectors) ✅

---

## 📦 NEXT STEPS

1. [ ] Convert `executor.py` and `router.py` to `async def` logic
2. [ ] Add per-strategy execution queues with Patricia integration
3. [ ] Monitor limiter hits + rejections (add to `/utils/logger.py`)
4. [ ] Stream price feeds via WebSocket (e.g. CCXT Pro or native)
5. [ ] Implement microsecond timers only if latency-critical
6. [ ] Build `/core/performance_tracker.py` for PnL & slippage

