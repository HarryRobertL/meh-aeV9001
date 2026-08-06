"""Deterministic Patricia tests — no randomness, allowlist only."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch

import ai_layer.patricia as patricia_mod
from ai_layer.patricia import Patricia, score_strategy


class TestPatriciaDeterministic(unittest.TestCase):
    def test_no_random_import_used(self):
        source_path = patricia_mod.__file__
        with open(source_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("import random", src)
        self.assertNotIn("random.sample", src)

    def test_score_deterministic(self):
        m = {"sharpe": 1.5, "drawdown": 0.1, "pnl": 10.0}
        self.assertEqual(score_strategy(m), score_strategy(m))

    def test_same_inputs_same_output(self):
        metrics = {
            "mean_reversion": {"sharpe": 1.5, "drawdown": 0.05, "pnl": 1.0},
            "supertrend": {"sharpe": 1.4, "drawdown": 0.05, "pnl": 2.0},
            "breakout": {"sharpe": 0.5, "drawdown": 0.2, "pnl": -1.0},
            "grid_trading": {"sharpe": 1.3, "drawdown": 0.1, "pnl": 0.5},
        }
        with patch("ai_layer.patricia.get_strategy_metrics", return_value=metrics), patch(
            "ai_layer.patricia.load_strategy_state",
            return_value={s: True for s in metrics},
        ), patch(
            "ai_layer.patricia._load_config",
            return_value={
                "live_allowlist": list(metrics.keys()),
                "patricia": {
                    "max_active": 3,
                    "min_sharpe": 1.2,
                    "max_drawdown": 0.15,
                    "require_positive_pnl": True,
                    "fallback": "top_k_by_score",
                },
            },
        ):
            a = Patricia("u1").get_active_strategies()
            b = Patricia("u1").get_active_strategies()
            self.assertEqual(a, b)
            self.assertTrue(set(a).issubset(set(metrics.keys())))
            self.assertNotIn("arbitrage", a)

    def test_quarantined_never_selected(self):
        with patch(
            "ai_layer.patricia.get_strategy_metrics",
            return_value={"arbitrage": {"sharpe": 9.0, "drawdown": 0.0, "pnl": 100.0}},
        ), patch(
            "ai_layer.patricia.load_strategy_state",
            return_value={"arbitrage": True, "mean_reversion": True},
        ), patch(
            "ai_layer.patricia._load_config",
            return_value={
                "live_allowlist": ["mean_reversion"],
                "patricia": {"max_active": 3, "fallback": "top_k_by_score"},
            },
        ):
            selected = Patricia("u1").get_active_strategies()
            self.assertNotIn("arbitrage", selected)

    def test_error_fail_closed(self):
        with patch(
            "ai_layer.patricia.get_strategy_metrics", side_effect=RuntimeError("boom")
        ), patch(
            "ai_layer.patricia._load_config",
            return_value={"live_allowlist": ["mean_reversion"], "patricia": {}},
        ), patch(
            "ai_layer.patricia.load_strategy_state", return_value={"mean_reversion": True}
        ):
            self.assertEqual(Patricia("u1").get_active_strategies(), [])


if __name__ == "__main__":
    unittest.main()
