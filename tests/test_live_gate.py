"""Live trading gate resolves paper unless soak + flags set."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch

from core.alpaca_broker import resolve_trading_base_url


class TestLiveGate(unittest.TestCase):
    def test_defaults_to_paper(self):
        with patch.dict(
            os.environ,
            {
                "ARBITRAX_TRADING_MODE": "paper",
                "ARBITRAX_LIVE_TRADING": "0",
                "ALPACA_PAPER_BASE_URL": "https://paper-api.alpaca.markets/v2",
            },
            clear=False,
        ):
            url = resolve_trading_base_url()
            self.assertIn("paper-api", url)

    def test_live_blocked_without_soak(self):
        with tempfile.TemporaryDirectory() as td:
            soak = os.path.join(td, "soak_passed.json")
            with patch.dict(
                os.environ,
                {
                    "ARBITRAX_TRADING_MODE": "live",
                    "ARBITRAX_LIVE_TRADING": "1",
                    "ARBITRAX_SOAK_PASSED_PATH": soak,
                    "ALPACA_PAPER_BASE_URL": "https://paper-api.alpaca.markets/v2",
                    "ALPACA_LIVE_BASE_URL": "https://api.alpaca.markets/v2",
                },
                clear=False,
            ):
                url = resolve_trading_base_url()
                self.assertIn("paper-api", url)

    def test_live_enabled_with_soak(self):
        with tempfile.TemporaryDirectory() as td:
            soak = os.path.join(td, "soak_passed.json")
            with open(soak, "w", encoding="utf-8") as f:
                json.dump({"passed": True}, f)
            with patch.dict(
                os.environ,
                {
                    "ARBITRAX_TRADING_MODE": "live",
                    "ARBITRAX_LIVE_TRADING": "1",
                    "ARBITRAX_SOAK_PASSED_PATH": soak,
                    "ALPACA_PAPER_BASE_URL": "https://paper-api.alpaca.markets/v2",
                    "ALPACA_LIVE_BASE_URL": "https://api.alpaca.markets/v2",
                },
                clear=False,
            ):
                url = resolve_trading_base_url()
                self.assertEqual(url, "https://api.alpaca.markets/v2")


if __name__ == "__main__":
    unittest.main()
