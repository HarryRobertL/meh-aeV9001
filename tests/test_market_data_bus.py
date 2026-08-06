"""Unit tests for MarketDataBus and AlpacaCryptoCollector synthetic seed."""

import time
import unittest

from data.collector import Bar, MarketDataBus, Quote, AlpacaCryptoCollector


class TestMarketDataBus(unittest.TestCase):
    def setUp(self):
        self.bus = MarketDataBus.reset_for_tests()

    def test_subscribe_callback(self):
        seen = []

        def on_tick(symbol, quote):
            seen.append((symbol, quote.bid, quote.ask))

        self.bus.subscribe("BTC/USD", on_tick)
        self.bus.publish_quote(Quote(symbol="BTC/USD", bid=100.0, ask=100.1))
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0], "BTC/USD")
        self.assertEqual(self.bus.get_quote("BTC/USD").bid, 100.0)

    def test_bar_seed_and_get(self):
        bars = [
            Bar(timestamp=i * 60_000, open=1, high=2, low=0.5, close=1.5, volume=10)
            for i in range(5)
        ]
        self.bus.seed_bars("ETH/USD", "15m", bars)
        got = self.bus.get_bars("ETH/USD", "15m", limit=3)
        self.assertEqual(len(got), 3)
        self.assertEqual(got[-1].timestamp, 4 * 60_000)

    def test_drop_oldest_on_overflow(self):
        tiny = MarketDataBus(maxlen=2, bar_capacity=2)
        tiny.publish_quote(Quote(symbol="SOL/USD", bid=1, ask=2))
        tiny.publish_quote(Quote(symbol="SOL/USD", bid=2, ask=3))
        tiny.publish_quote(Quote(symbol="SOL/USD", bid=3, ask=4))
        self.assertGreaterEqual(tiny.stats.dropped, 1)
        self.assertEqual(tiny.get_quote("SOL/USD").bid, 3)

    def test_collector_synthetic_seed(self):
        bus = MarketDataBus.reset_for_tests()
        collector = AlpacaCryptoCollector(bus=bus, symbols=["BTC/USD", "ETH/USD"])
        collector.api_key = ""
        collector.api_secret = ""
        collector.seed_bars_once(timeframes=["1m", "5m", "15m"], limit=30)
        self.assertGreaterEqual(len(bus.get_bars("BTC/USD", "15m", limit=50)), 30)
        self.assertIsNotNone(bus.get_quote("BTC/USD"))


if __name__ == "__main__":
    unittest.main()
