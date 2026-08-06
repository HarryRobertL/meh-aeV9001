# data

Unified Alpaca crypto market-data layer.

## Components

- `MarketDataBus` — process-wide singleton for quotes, trades, and OHLCV rings
- `AlpacaCryptoCollector` — one-time REST bar seed + long-lived crypto WebSocket
- Synthetic feeder when `ALPACA_API_KEY` / `ALPACA_API_SECRET` are unset

## Bootstrap

```python
from data.collector import bootstrap_market_data

bus, collector = bootstrap_market_data(symbols=["BTC/USD", "ETH/USD"])
# strategies consume bus.get_bars / bus.get_quote only
collector.stop()
```

Strategies must never call REST; seeding happens only inside the collector during engine start.
