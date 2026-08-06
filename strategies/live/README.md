# strategies/live

Bus-driven live strategies. Hot path is event-driven `on_data(bar)` via
`core.runtime.RegimeTradingRuntime` with hierarchical exclusive routing.

## Hierarchy

| MacroRegime | Tactical | Strategy |
|-------------|----------|----------|
| MEAN_REVERSION | — | `mean_reversion` (ETH/USD) |
| RANGING_LOW_VOL | — | `grid_trading` (SOL/USD) |
| TREND | BREAKOUT | `breakout` (AVAX/USD) |
| TREND | SUPERTREND | `supertrend` (BTC/USD) |
| SYSTEM_HALT | — | OMS flatten |
| UNKNOWN | — | no-op |

Exactly one strategy runs per bar event. Vol daemon (5s) sets macro; quant daemon (10s) votes trend model.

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
- No NATR / quant voting on the hot path
- Alpaca crypto symbols (`BTC/USD`, …)
