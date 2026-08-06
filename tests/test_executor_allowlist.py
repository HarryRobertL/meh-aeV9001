"""Executor only loads live_allowlist modules."""

import unittest
from unittest.mock import MagicMock, patch

from core.executor import Executor


class TestExecutorAllowlist(unittest.TestCase):
    def test_refuses_archived_and_meta_names(self):
        bus = MagicMock()
        ex = Executor(bus, "wallet_test")
        for name in (
            "arbitrage",
            "triangular_arbitrage",
            "sentiment_nlp",
            "statistical_arbitrage",
            "quant_model_switcher",
            "volatility_switcher",
        ):
            with patch.object(ex, "_get_strategy") as get_strat:
                ex.execute_strategy(name, {})
                get_strat.assert_not_called()

    def test_meta_has_no_strategy_class(self):
        import strategies.meta.quant_model_switcher as quant
        import strategies.meta.volatility_switcher as vol

        self.assertFalse(hasattr(quant, "Strategy"))
        self.assertFalse(hasattr(vol, "Strategy"))
        self.assertTrue(callable(quant.suggest_allocations))
        self.assertTrue(hasattr(vol, "VolatilityRegimeSwitcher"))
        self.assertTrue(callable(vol.calculate_natr_fast))

    def test_archived_has_no_strategy_class(self):
        from strategies.archived import arbitrage

        self.assertFalse(hasattr(arbitrage, "Strategy"))
        self.assertTrue(hasattr(arbitrage, "ArchivedStrategy"))


if __name__ == "__main__":
    unittest.main()
