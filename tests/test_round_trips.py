"""Round-trip ledger tests."""

import os
import tempfile
import unittest

from utils import round_trips


class TestRoundTrips(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        os.environ["ARBITRAX_ROUND_TRIPS_CSV"] = os.path.join(self._td.name, "trips.csv")
        os.environ["ARBITRAX_OPEN_LOTS_PATH"] = os.path.join(self._td.name, "lots.json")

    def test_entry_exit_pnl(self):
        round_trips.record_entry(
            strategy="mean_reversion",
            symbol="ETH/USD",
            qty=0.01,
            entry_px=100.0,
            entry_mid=100.0,
            client_order_id="ax_test_entry",
        )
        closed = round_trips.record_exit(
            symbol="ETH/USD",
            qty=0.01,
            exit_px=102.0,
            exit_mid=102.0,
            exit_reason="take_profit",
            client_order_id="ax_test_exit",
        )
        self.assertEqual(len(closed), 1)
        self.assertAlmostEqual(float(closed[0]["pnl"]), 0.02)
        summary = round_trips.summarize()
        self.assertEqual(summary["trades"], 1)
        self.assertEqual(summary["win_rate"], 1.0)
        metrics = round_trips.metrics_for_patricia()
        self.assertIn("mean_reversion", metrics)


if __name__ == "__main__":
    unittest.main()
