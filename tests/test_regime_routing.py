"""Regime meta-routing: circular buffers, hysteresis, exclusive router, bar push."""

from __future__ import annotations

import time
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from core.regime_manager import (
    AtomicEngineState,
    MarketRegime,
    RegimeDetectionDaemon,
    SharedEngineState,
)
from data.collector import Bar, MarketDataBus
from strategies.meta.volatility_switcher import VolatilityRegimeSwitcher, calculate_natr_fast


class TestCircularBuffer(unittest.TestCase):
    def test_buffer_object_id_stable(self):
        sw = VolatilityRegimeSwitcher("BTC/USD", max_lookback=8, atr_period=3)
        hid = id(sw._high_buffer)
        lid = id(sw._low_buffer)
        cid = id(sw._close_buffer)
        for i in range(20):
            sw.update_ticks_and_shift(10 + i, 9 + i, 9.5 + i)
        self.assertEqual(id(sw._high_buffer), hid)
        self.assertEqual(id(sw._low_buffer), lid)
        self.assertEqual(id(sw._close_buffer), cid)
        self.assertEqual(sw.count, 8)

    def test_natr_smoke(self):
        n = 40
        closes = np.linspace(100.0, 110.0, n)
        highs = closes + 1.0
        lows = closes - 1.0
        natr = calculate_natr_fast(highs, lows, closes, 14)
        self.assertGreater(natr, 0.0)
        sw = VolatilityRegimeSwitcher("BTC/USD", max_lookback=50, mode_threshold=0.02, atr_period=14)
        for i in range(n):
            sw.update_ticks_and_shift(float(highs[i]), float(lows[i]), float(closes[i]))
        contract = sw.evaluate_regime_state(time.time_ns())
        self.assertIn(contract.active_regime, (MarketRegime.MEAN_REVERSION, MarketRegime.TREND_FOLLOWING))


class TestHysteresis(unittest.TestCase):
    def test_requires_confirm_and_dwell(self):
        sw = VolatilityRegimeSwitcher("BTC/USD", max_lookback=50, mode_threshold=0.5, atr_period=5)
        # Low vol → MEAN_REVERSION once armed
        for i in range(30):
            c = 100.0 + (i % 2) * 0.01
            sw.update_ticks_and_shift(c + 0.05, c - 0.05, c)

        atomic = AtomicEngineState(SharedEngineState(active_regime=MarketRegime.UNKNOWN))
        daemon = RegimeDetectionDaemon(
            sw,
            atomic,
            interval_s=60,
            hysteresis_confirm=2,
            min_dwell_s=30.0,
        )
        # First evals can leave UNKNOWN or flip after confirm from UNKNOWN (dwell bypassed).
        s1 = daemon.evaluate_once()
        s2 = daemon.evaluate_once()
        self.assertEqual(s2.active_regime, MarketRegime.MEAN_REVERSION)

        # Force trend by lowering threshold via monkeypatch on switcher
        sw.mode_threshold = 0.00001
        # First disagree — should not flip yet (confirm=2) if already MR
        daemon._last_flip_monotonic = time.monotonic()  # dwell blocks
        before = atomic.load().active_regime
        daemon.evaluate_once()
        self.assertEqual(atomic.load().active_regime, before)
        daemon.evaluate_once()
        # Still blocked by dwell
        self.assertEqual(atomic.load().active_regime, before)

        daemon._last_flip_monotonic = time.monotonic() - 100
        daemon._pending_regime = None
        daemon._pending_count = 0
        daemon.evaluate_once()
        daemon.evaluate_once()
        self.assertEqual(atomic.load().active_regime, MarketRegime.TREND_FOLLOWING)


class TestBarPush(unittest.TestCase):
    def test_publish_bar_notifies_subscribers(self):
        bus = MarketDataBus.reset_for_tests()
        seen = []

        def cb(symbol, timeframe, bar):
            seen.append((symbol, timeframe, bar.close))

        bus.subscribe_bars("BTC/USD", "1m", cb)
        bus.publish_bar(
            "BTC/USD",
            "1m",
            Bar(timestamp=1, open=1, high=2, low=0.5, close=1.5, volume=1),
        )
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0], "BTC/USD")
        self.assertEqual(seen[0][2], 1.5)

        bus.seed_bars(
            "BTC/USD",
            "1m",
            [Bar(timestamp=2, open=1, high=2, low=0.5, close=9.0, volume=1)],
        )
        # seed must not fan-out
        self.assertEqual(len(seen), 1)


class TestExclusiveRouter(unittest.TestCase):
    def test_trend_routes_only_breakout(self):
        from core.runtime import RegimeTradingRuntime

        bus = MarketDataBus.reset_for_tests()
        # Seed enough 1m BTC for switcher
        for i in range(40):
            c = 50_000 + i * 100
            bus.publish_bar(
                "BTC/USD",
                "1m",
                Bar(timestamp=i * 60_000, open=c, high=c + 50, low=c - 50, close=c, volume=1),
            )
        for i in range(40):
            c = 20 + i * 0.1
            bus.publish_bar(
                "AVAX/USD",
                "15m",
                Bar(timestamp=i * 900_000, open=c, high=c + 1, low=c - 1, close=c, volume=1),
            )
            bus.publish_bar(
                "ETH/USD",
                "15m",
                Bar(timestamp=i * 900_000, open=3000 + i, high=3010 + i, low=2990 + i, close=3000 + i, volume=1),
            )

        rt = RegimeTradingRuntime(bus, "wallet_test", {})
        rt.atomic.store(
            SharedEngineState(
                active_regime=MarketRegime.TREND_FOLLOWING,
                current_volatility_score=0.05,
                symbol="BTC/USD",
                timestamp_ns=1,
            )
        )
        # Don't start daemon — manually wire subscriptions like start()
        rt._seed_switcher_from_bus()
        bus.subscribe_bars(rt.regime_symbol, rt.regime_timeframe, rt._on_bar)
        for (sym, tf) in rt._symbol_to_strategy:
            bus.subscribe_bars(sym, tf, rt._on_bar)

        mr = rt._strategies["mean_reversion"]
        bo = rt._strategies["breakout"]
        with patch.object(mr, "on_data", wraps=mr.on_data) as mr_on, patch.object(
            bo, "on_data", wraps=bo.on_data
        ) as bo_on, patch.object(rt.executor, "dispatch_result"):
            bus.publish_bar(
                "AVAX/USD",
                "15m",
                Bar(timestamp=99 * 900_000, open=30, high=40, low=29, close=39, volume=1),
            )
            bo_on.assert_called()
            mr_on.assert_not_called()

            bus.publish_bar(
                "ETH/USD",
                "15m",
                Bar(timestamp=99 * 900_000, open=3100, high=3110, low=3090, close=3105, volume=1),
            )
            # Still TREND — mean_reversion must not fire
            mr_on.assert_not_called()

    def test_hot_path_never_evaluates_switcher(self):
        from core.runtime import RegimeTradingRuntime

        bus = MarketDataBus.reset_for_tests()
        rt = RegimeTradingRuntime(bus, "wallet_test", {})
        rt.atomic.store(
            SharedEngineState(active_regime=MarketRegime.MEAN_REVERSION, symbol="BTC/USD")
        )
        with patch.object(rt.switcher, "evaluate_regime_state") as ev:
            rt._on_bar(
                "ETH/USD",
                "15m",
                Bar(timestamp=1, open=1, high=1, low=1, close=1, volume=1),
            )
            ev.assert_not_called()

    def test_supertrend_not_in_router(self):
        from core.runtime import DEFAULT_ROUTER, RegimeTradingRuntime

        self.assertNotIn("supertrend", DEFAULT_ROUTER.values())
        self.assertNotIn("grid_trading", DEFAULT_ROUTER.values())
        bus = MarketDataBus.reset_for_tests()
        rt = RegimeTradingRuntime(bus, "w", {})
        self.assertNotIn("supertrend", rt._strategies)
        self.assertNotIn("grid_trading", rt._strategies)


class TestMetaHasNoStrategy(unittest.TestCase):
    def test_volatility_switcher_api(self):
        import strategies.meta.volatility_switcher as vol

        self.assertFalse(hasattr(vol, "Strategy"))
        self.assertTrue(hasattr(vol, "VolatilityRegimeSwitcher"))


if __name__ == "__main__":
    unittest.main()
