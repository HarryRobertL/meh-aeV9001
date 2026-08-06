# strategies/live

Bus-driven live strategies. Hot path is event-driven `on_data(bar)` via `core.runtime.RegimeTradingRuntime`.

## Regime router (exclusive)

| Regime | Strategy |
|--------|----------|
| MEAN_REVERSION | `mean_reversion` |
| TREND_FOLLOWING | `breakout` |
| SYSTEM_HALT | OMS flatten |
| UNKNOWN | no-op |

`supertrend` and `grid_trading` remain allowlisted for future regimes but are **never** invoked by the hot path.

## Contract

```python
class Strategy(BaseStrategy):
    symbol = "BTC/USD"
    signal_timeframe = "15m"

    def on_data(self, bar) -> dict | None:
        ...
```

Hard rules:
- No `ccxt` / `fetch_*`
- No NATR / regime math on the hot path
- Alpaca crypto symbols (`BTC/USD`, …)
