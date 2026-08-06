# strategies/live

Bus-driven live strategies. All market data comes from `data.collector.MarketDataBus`.

## Contract

Every strategy subclasses `strategies.live.base.BaseStrategy`:

```python
class Strategy(BaseStrategy):
    symbol = "BTC/USD"

    def run(self) -> dict:
        if self.warming_up(50, timeframe="5m"):
            return self.hold_warming()
        df = self.bars_df(timeframe="5m", limit=50)
        ...
```

Hard rules:
- No `ccxt`
- No `fetch_ohlcv` / `fetch_ticker`
- Alpaca crypto symbols (`BTC/USD`, …)
