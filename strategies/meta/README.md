# strategies/meta

SaaS IP modules for the hierarchical engine. **Not** live Strategy classes.

| Module | Role |
|--------|------|
| `volatility_switcher.py` | Numba NATR dual-band → `MacroRegime` (vol daemon) |
| `quant_model_switcher.py` | `vote_trend_model` → breakout vs supertrend (quant daemon) |

- Hot path only reads `AtomicEngineState.load()`
- Daemons alone call `evaluate_regime_state` / `vote_trend_model`
