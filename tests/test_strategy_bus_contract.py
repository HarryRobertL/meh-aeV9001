"""Live strategies consume MarketDataBus only — no ccxt / fetch_*."""

import unittest

from data.collector import Bar, MarketDataBus, Quote
from strategies.live import mean_reversion


class TestStrategyBusContract(unittest.TestCase):
    def setUp(self):
        self.bus = MarketDataBus.reset_for_tests()
        now = 1_700_000_000_000
        bars = []
        price = 3500.0
        for i in range(40):
            c = price + ((i % 5) - 2) * 10
            bars.append(
                Bar(
                    timestamp=now + i * 900_000,
                    open=price,
                    high=max(price, c) + 5,
                    low=min(price, c) - 5,
                    close=c,
                    volume=1.0,
                )
            )
            price = c
        self.bus.seed_bars("ETH/USD", "15m", bars)
        self.bus.publish_quote(Quote(symbol="ETH/USD", bid=price - 1, ask=price + 1))

    def test_mean_reversion_uses_bus(self):
        strategy = mean_reversion.Strategy(self.bus, "wallet_test", {})
        self.assertFalse(hasattr(strategy, "client"))
        result = strategy.run()
        self.assertTrue(
            "signal" in result or "side" in result,
            f"unexpected result keys: {result.keys()}",
        )
        if "signal" in result:
            self.assertIn(result["signal"], {"buy", "sell", "hold", "warming_up"})
        if "side" in result:
            self.assertIn(result["side"], {"buy", "sell"})
            self.assertEqual(result["strategy"], "mean_reversion")

    def test_no_ccxt_import_in_module(self):
        import inspect
        import strategies.live.mean_reversion as mod

        source = inspect.getsource(mod)
        self.assertNotIn("fetch_ohlcv", source)
        self.assertNotIn("fetch_ticker", source)
        self.assertNotIn("import ccxt", source)


if __name__ == "__main__":
    unittest.main()
