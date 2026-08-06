"""Hierarchical regime routing: dual bands, exclusivity, quant vote, snapshot preserve."""

from __future__ import annotations

import time
import unittest
from unittest.mock import patch

import numpy as np

from core.regime_manager import (
    AtomicEngineState,
    MacroRegime,
    QuantTrendVotingDaemon,
    RegimeDetectionDaemon,
    SharedEngineState,
    TacticalTrendSelection,
    resolve_active_strategy,
)
from data.collector import Bar, MarketDataBus
from strategies.meta.volatility_switcher import VolatilityRegimeSwitcher, calculate_natr_fast


class TestCircularBuffer(unittest.TestCase):
    def test_buffer_object_id_stable(self):
        sw = VolatilityRegimeSwitcher("BTC/USD", max_lookback=8, atr_period=3)
        hid = id(sw._high_buffer)
        for i in range(20):
            sw.update_ticks_and_shift(10 + i, 9 + i, 9.5 + i)
        self.assertEqual(id(sw._high_buffer), hid)
        self.assertEqual(sw.count, 8)

    def test_natr_smoke(self):
        n = 40
        closes = np.linspace(100.0, 110.0, n)
        highs = closes + 1.0
        lows = closes - 1.0
        natr = calculate_natr_fast(highs, lows, closes, 14)
        self.assertGreater(natr, 0.0)


class TestDualBands(unittest.TestCase):
    def _feed(self, sw: VolatilityRegimeSwitcher, closes: np.ndarray, half_range: float):
        for c in closes:
            sw.update_ticks_and_shift(float(c + half_range), float(c - half_range), float(c))

    def test_high_natr_trend(self):
        sw = VolatilityRegimeSwitcher(
            "BTC/USD", max_lookback=50, trend_threshold=0.02, range_threshold=0.01, atr_period=5
        )
        # Wide ranges → high NATR
        closes = np.full(30, 100.0)
        self._feed(sw, closes, half_range=5.0)
        c = sw.evaluate_regime_state(1)
        self.assertEqual(c.macro_regime, MacroRegime.TREND)

    def test_very_low_natr_ranging(self):
        sw = VolatilityRegimeSwitcher(
            "BTC/USD", max_lookback=50, trend_threshold=0.02, range_threshold=0.01, atr_period=5
        )
        closes = np.full(30, 100.0)
        self._feed(sw, closes, half_range=0.05)  # NATR ~ 0.001
        c = sw.evaluate_regime_state(1)
        self.assertEqual(c.macro_regime, MacroRegime.RANGING_LOW_VOL)

    def test_mid_natr_mean_reversion(self):
        sw = VolatilityRegimeSwitcher(
            "BTC/USD", max_lookback=50, trend_threshold=0.05, range_threshold=0.005, atr_period=5
        )
        closes = np.full(30, 100.0)
        self._feed(sw, closes, half_range=1.0)  # NATR ~ 0.02 mid band
        c = sw.evaluate_regime_state(1)
        self.assertEqual(c.macro_regime, MacroRegime.MEAN_REVERSION)


class TestResolve(unittest.TestCase):
    def test_resolve_matrix(self):
        self.assertEqual(
            resolve_active_strategy(
                SharedEngineState(macro_regime=MacroRegime.MEAN_REVERSION)
            ),
            "mean_reversion",
        )
        self.assertEqual(
            resolve_active_strategy(
                SharedEngineState(macro_regime=MacroRegime.RANGING_LOW_VOL)
            ),
            "grid_trading",
        )
        self.assertEqual(
            resolve_active_strategy(
                SharedEngineState(
                    macro_regime=MacroRegime.TREND,
                    active_trend_model=TacticalTrendSelection.BREAKOUT,
                )
            ),
            "breakout",
        )
        self.assertEqual(
            resolve_active_strategy(
                SharedEngineState(
                    macro_regime=MacroRegime.TREND,
                    active_trend_model=TacticalTrendSelection.SUPERTREND,
                )
            ),
            "supertrend",
        )
        self.assertIsNone(
            resolve_active_strategy(SharedEngineState(macro_regime=MacroRegime.UNKNOWN))
        )


class TestHysteresisPreserveTactical(unittest.TestCase):
    def test_vol_daemon_preserves_trend_model(self):
        sw = VolatilityRegimeSwitcher(
            "BTC/USD", max_lookback=50, trend_threshold=0.5, range_threshold=0.01, atr_period=5
        )
        for i in range(30):
            c = 100.0 + (i % 2) * 0.01
            sw.update_ticks_and_shift(c + 0.05, c - 0.05, c)

        atomic = AtomicEngineState(
            SharedEngineState(
                macro_regime=MacroRegime.UNKNOWN,
                active_trend_model=TacticalTrendSelection.SUPERTREND,
            )
        )
        daemon = RegimeDetectionDaemon(
            sw, atomic, interval_s=60, hysteresis_confirm=2, min_dwell_s=30.0
        )
        daemon.evaluate_once()
        daemon.evaluate_once()
        snap = atomic.load()
        self.assertIn(
            snap.macro_regime,
            (MacroRegime.MEAN_REVERSION, MacroRegime.RANGING_LOW_VOL),
        )
        self.assertEqual(snap.active_trend_model, TacticalTrendSelection.SUPERTREND)


class TestQuantVote(unittest.TestCase):
    def test_vote_flips_after_confirm(self):
        atomic = AtomicEngineState(
            SharedEngineState(
                macro_regime=MacroRegime.TREND,
                active_trend_model=TacticalTrendSelection.BREAKOUT,
            )
        )
        daemon = QuantTrendVotingDaemon(
            atomic,
            "wallet_test",
            interval_s=60,
            hysteresis_confirm=2,
            min_dwell_s=0,
            default_model=TacticalTrendSelection.BREAKOUT,
        )
        metrics = {
            "breakout": {"sharpe": 0.5, "drawdown": 0.1, "pnl": 1.0},
            "supertrend": {"sharpe": 3.0, "drawdown": 0.05, "pnl": 10.0},
        }
        with patch(
            "strategies.meta.quant_model_switcher.get_strategy_metrics",
            return_value=metrics,
        ):
            daemon.evaluate_once()
            self.assertEqual(atomic.load().active_trend_model, TacticalTrendSelection.BREAKOUT)
            daemon.evaluate_once()
            snap = atomic.load()
            self.assertEqual(snap.active_trend_model, TacticalTrendSelection.SUPERTREND)
            self.assertEqual(snap.macro_regime, MacroRegime.TREND)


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
        bus.seed_bars(
            "BTC/USD",
            "1m",
            [Bar(timestamp=2, open=1, high=2, low=0.5, close=9.0, volume=1)],
        )
        self.assertEqual(len(seen), 1)


class TestExclusiveRouter(unittest.TestCase):
    def _seed_bus(self, bus: MarketDataBus) -> None:
        for i in range(40):
            c = 50_000 + i
            bus.publish_bar(
                "BTC/USD",
                "1m",
                Bar(timestamp=i * 60_000, open=c, high=c + 10, low=c - 10, close=c, volume=1),
            )
            bus.publish_bar(
                "BTC/USD",
                "5m",
                Bar(timestamp=i * 300_000, open=c, high=c + 10, low=c - 10, close=c, volume=1),
            )
            bus.publish_bar(
                "AVAX/USD",
                "15m",
                Bar(timestamp=i * 900_000, open=20 + i * 0.1, high=21, low=19, close=20 + i * 0.1, volume=1),
            )
            bus.publish_bar(
                "ETH/USD",
                "15m",
                Bar(timestamp=i * 900_000, open=3000 + i, high=3010 + i, low=2990 + i, close=3000 + i, volume=1),
            )
            bus.publish_bar(
                "SOL/USD",
                "5m",
                Bar(timestamp=i * 300_000, open=100 + i, high=101 + i, low=99 + i, close=100 + i, volume=1),
            )

    def test_all_four_cached(self):
        from core.runtime import ALL_LIVE_STRATEGIES, RegimeTradingRuntime

        bus = MarketDataBus.reset_for_tests()
        rt = RegimeTradingRuntime(bus, "wallet_test", {})
        for name in ALL_LIVE_STRATEGIES:
            self.assertIn(name, rt._strategies)

    def test_grid_route_exclusive(self):
        from core.runtime import RegimeTradingRuntime

        bus = MarketDataBus.reset_for_tests()
        self._seed_bus(bus)
        rt = RegimeTradingRuntime(bus, "wallet_test", {})
        rt.atomic.store(
            SharedEngineState(
                macro_regime=MacroRegime.RANGING_LOW_VOL,
                active_trend_model=TacticalTrendSelection.BREAKOUT,
                symbol="BTC/USD",
            )
        )
        bus.subscribe_bars(rt.regime_symbol, rt.regime_timeframe, rt._on_bar)
        for (sym, tf) in rt._symbol_to_strategy:
            bus.subscribe_bars(sym, tf, rt._on_bar)

        grid = rt._strategies["grid_trading"]
        mr = rt._strategies["mean_reversion"]
        bo = rt._strategies["breakout"]
        st = rt._strategies["supertrend"]
        with patch.object(grid, "on_data", wraps=grid.on_data) as g_on, patch.object(
            mr, "on_data"
        ) as mr_on, patch.object(bo, "on_data") as bo_on, patch.object(
            st, "on_data"
        ) as st_on, patch.object(rt.executor, "dispatch_result"):
            bus.publish_bar(
                "SOL/USD",
                "5m",
                Bar(timestamp=99 * 300_000, open=150, high=151, low=149, close=150, volume=1),
            )
            g_on.assert_called()
            mr_on.assert_not_called()
            bo_on.assert_not_called()
            st_on.assert_not_called()

    def test_trend_supertrend_exclusive(self):
        from core.runtime import RegimeTradingRuntime

        bus = MarketDataBus.reset_for_tests()
        self._seed_bus(bus)
        rt = RegimeTradingRuntime(bus, "wallet_test", {})
        rt.atomic.store(
            SharedEngineState(
                macro_regime=MacroRegime.TREND,
                active_trend_model=TacticalTrendSelection.SUPERTREND,
                symbol="BTC/USD",
            )
        )
        bus.subscribe_bars(rt.regime_symbol, rt.regime_timeframe, rt._on_bar)
        for (sym, tf) in rt._symbol_to_strategy:
            bus.subscribe_bars(sym, tf, rt._on_bar)

        st = rt._strategies["supertrend"]
        bo = rt._strategies["breakout"]
        with patch.object(st, "on_data", wraps=st.on_data) as st_on, patch.object(
            bo, "on_data"
        ) as bo_on, patch.object(rt.executor, "dispatch_result"):
            bus.publish_bar(
                "BTC/USD",
                "5m",
                Bar(timestamp=99 * 300_000, open=51000, high=51100, low=50900, close=51050, volume=1),
            )
            st_on.assert_called()
            bo_on.assert_not_called()

    def test_hot_path_never_evaluates(self):
        from core.runtime import RegimeTradingRuntime

        bus = MarketDataBus.reset_for_tests()
        rt = RegimeTradingRuntime(bus, "wallet_test", {})
        rt.atomic.store(
            SharedEngineState(macro_regime=MacroRegime.MEAN_REVERSION, symbol="BTC/USD")
        )
        with patch.object(rt.switcher, "evaluate_regime_state") as ev, patch(
            "strategies.meta.quant_model_switcher.vote_trend_model"
        ) as vote:
            rt._on_bar(
                "ETH/USD",
                "15m",
                Bar(timestamp=1, open=1, high=1, low=1, close=1, volume=1),
            )
            ev.assert_not_called()
            vote.assert_not_called()


if __name__ == "__main__":
    unittest.main()
