"""Idempotent client_order_id + submitted store tests."""

import os
import tempfile
import unittest

from utils.order_ids import (
    has_submitted_id,
    make_client_order_id,
    record_submitted_id,
)


class TestOrderIds(unittest.TestCase):
    def test_deterministic(self):
        a = make_client_order_id("mean_reversion", "ETH/USD", "buy", "1700000000000")
        b = make_client_order_id("mean_reversion", "ETH/USD", "buy", "1700000000000")
        self.assertEqual(a, b)
        self.assertLessEqual(len(a), 48)
        self.assertTrue(a.startswith("ax_"))

    def test_different_bars_differ(self):
        a = make_client_order_id("mean_reversion", "ETH/USD", "buy", "1")
        b = make_client_order_id("mean_reversion", "ETH/USD", "buy", "2")
        self.assertNotEqual(a, b)

    def test_submitted_store(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "ids.json")
            cid = make_client_order_id("supertrend", "BTC/USD", "sell", "99")
            self.assertFalse(has_submitted_id(cid, path=path))
            record_submitted_id(cid, {"venue": "x"}, path=path)
            self.assertTrue(has_submitted_id(cid, path=path))


if __name__ == "__main__":
    unittest.main()
