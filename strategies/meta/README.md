# strategies/meta

Advisory / SaaS IP modules. **Not** importable as live strategies by Executor.

| Module | Role |
|--------|------|
| `volatility_switcher.py` | `VolatilityRegimeSwitcher` — Numba NATR + circular buffers; owned by `RegimeDetectionDaemon` |
| `quant_model_switcher.py` | Suggest allocation weights (future daemon voter; not on hot path) |

- No `Strategy` class on the execution path
- Hot path only reads `AtomicEngineState.load()` from `core.regime_manager`
- Daemon (every 5s) alone calls `evaluate_regime_state`
