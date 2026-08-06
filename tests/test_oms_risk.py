"""OMS signal mapping, inventory clamp, brackets, and flatten tests."""

import unittest
from unittest.mock import MagicMock, patch

from core.oms import (
    OpenPosition,
    OrderIntent,
    OrderManagementSystem,
    OrderState,
    PortfolioSnapshot,
    signal_to_intent,
)
from utils.risk import RiskLimits, RiskManager


def _mock_broker():
    broker = MagicMock()
    broker.get_account.return_value = {
        "equity": "10000",
        "last_equity": "10000",
        "cash": "10000",
        "buying_power": "10000",
        "trading_blocked": False,
        "account_blocked": False,
    }
    broker.get_positions.return_value = []
    broker.get_open_orders.return_value = []
    broker.get_order_by_client_id.return_value = None
    return broker


class TestSignalToIntent(unittest.TestCase):
    def test_buy_signal(self):
        intent = signal_to_intent(
            "mean_reversion",
            {"side": "buy", "symbol": "ETH/USD", "amount": 0.01, "price": 3500},
        )
        self.assertIsNotNone(intent)
        self.assertEqual(intent.side, "buy")
        self.assertEqual(intent.symbol, "ETH/USD")
        self.assertIsNotNone(intent.tp_pct)
        self.assertIsNotNone(intent.sl_pct)

    def test_hold_skipped(self):
        self.assertIsNone(signal_to_intent("x", {"signal": "hold", "exposure": 0}))

    def test_multi_leg_skipped(self):
        self.assertIsNone(
            signal_to_intent(
                "triangular_arbitrage",
                {"side": "buy", "symbol": "BTC/USD > ETH/USD > BTC/ETH", "amount": 0.01},
            )
        )


class TestPreTradeRisk(unittest.TestCase):
    def setUp(self):
        self.risk = RiskManager("u1", limits=RiskLimits(max_order_notional=100, max_qty_eth=0.05))

    def test_fat_finger(self):
        intent = OrderIntent("mr", "ETH/USD", "buy", qty=1.0, mark_price=3500)
        snap = PortfolioSnapshot(equity=10000, buying_power=5000, mids={"ETH/USD": 3500})
        d = self.risk.pre_trade(intent, snap)
        self.assertFalse(d.allowed)
        self.assertIn("fat_finger", d.reason)

    def test_allows_small(self):
        intent = OrderIntent("mr", "ETH/USD", "buy", qty=0.01, mark_price=3500)
        snap = PortfolioSnapshot(equity=10000, buying_power=5000, mids={"ETH/USD": 3500})
        d = self.risk.pre_trade(intent, snap)
        self.assertTrue(d.allowed)

    def test_reject_sell_with_zero_inventory(self):
        intent = OrderIntent("mr", "ETH/USD", "sell", qty=0.01, mark_price=3500)
        snap = PortfolioSnapshot(equity=10000, buying_power=5000, positions={}, mids={"ETH/USD": 3500})
        d = self.risk.pre_trade(intent, snap)
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "no_inventory")


class TestInventoryClamp(unittest.TestCase):
    def test_clamp_sell_to_owned(self):
        broker = _mock_broker()
        risk = RiskManager("u1", limits=RiskLimits(max_order_notional=500, max_qty_eth=1.0))
        oms = OrderManagementSystem(broker, risk, live_orders=False)
        risk.bind_oms(oms)
        oms.positions["ETH/USD"] = OpenPosition("ETH/USD", qty=0.01, avg_entry_price=1900.0)
        intent = OrderIntent("mr", "ETH/USD", "sell", qty=0.05, mark_price=1900)
        snap = PortfolioSnapshot(positions={"ETH/USD": 0.01}, mids={"ETH/USD": 1900})
        oms.clamp_sell_intent(intent, snap)
        self.assertAlmostEqual(intent.qty, 0.01)

    def test_clamp_then_submit_qty(self):
        broker = _mock_broker()
        broker.get_positions.return_value = [{"symbol": "ETH/USD", "qty": "0.01"}]
        risk = RiskManager("u1", limits=RiskLimits(max_order_notional=500, max_qty_eth=1.0))
        oms = OrderManagementSystem(broker, risk, live_orders=True)
        risk.bind_oms(oms)
        oms.positions["ETH/USD"] = OpenPosition("ETH/USD", qty=0.01, avg_entry_price=1900.0)

        submitted = {}

        def _capture(**kwargs):
            submitted.update(kwargs)
            return {"id": "oid1", "status": "accepted"}

        broker.submit_order.side_effect = _capture
        broker.wait_order_terminal.return_value = {
            "id": "oid1",
            "status": "filled",
            "filled_qty": "0.01",
            "filled_avg_price": "1900",
        }
        broker.get_order_by_client_id.return_value = None

        intent = OrderIntent(
            "mr",
            "ETH/USD",
            "sell",
            qty=0.05,
            mark_price=1900,
            client_order_id="ax_clamp_test_001",
        )
        with patch("core.oms.has_submitted_id", return_value=False), patch(
            "core.oms.record_submitted_id"
        ):
            order = oms.submit(intent, mids={"ETH/USD": 1900})
        self.assertAlmostEqual(float(submitted.get("qty", 0)), 0.01)
        self.assertEqual(order.state, OrderState.FILLED)

    def test_submit_rejects_naked_sell(self):
        broker = _mock_broker()
        risk = RiskManager("u1", limits=RiskLimits(max_order_notional=500))
        oms = OrderManagementSystem(broker, risk, live_orders=True)
        risk.bind_oms(oms)
        intent = OrderIntent(
            "mr", "ETH/USD", "sell", qty=0.05, mark_price=1900, client_order_id="ax_naked_1"
        )
        with patch("core.oms.has_submitted_id", return_value=False):
            order = oms.submit(intent, mids={"ETH/USD": 1900})
        self.assertEqual(order.state, OrderState.REJECTED)
        self.assertEqual(order.last_error, "no_inventory")
        broker.submit_order.assert_not_called()
    def test_apply_fill_sets_brackets(self):
        broker = _mock_broker()
        risk = RiskManager("u1")
        oms = OrderManagementSystem(broker, risk, live_orders=False)
        intent = OrderIntent("mr", "ETH/USD", "buy", qty=0.01, tp_pct=0.02, sl_pct=0.01)
        oms.apply_fill("ETH/USD", "buy", 0.01, 100.0, intent)
        pos = oms.positions["ETH/USD"]
        self.assertAlmostEqual(pos.tp_price, 102.0)
        self.assertAlmostEqual(pos.sl_price, 99.0)

    def test_bracket_tp_triggers_flatten(self):
        broker = _mock_broker()
        risk = RiskManager("u1", limits=RiskLimits(max_order_notional=500, max_qty_eth=1))
        oms = OrderManagementSystem(broker, risk, live_orders=False)
        risk.bind_oms(oms)
        oms.positions["ETH/USD"] = OpenPosition(
            "ETH/USD", qty=0.01, avg_entry_price=100.0, tp_price=102.0, sl_price=99.0
        )
        n = oms.evaluate_brackets({"ETH/USD": 103.0})
        self.assertEqual(n, 1)
        # dry-run risk exit clears on kill path only; for TP dry-run reject keeps ledger
        # Force live_orders false → flatten rejects with live_orders_disabled
        self.assertIn("ETH/USD", oms.positions)

    def test_hard_kill_clears_ledger(self):
        broker = _mock_broker()
        broker.get_positions.return_value = [
            {"symbol": "ETH/USD", "qty": "0.01", "avg_entry_price": "1900"}
        ]
        risk = RiskManager("u1", limits=RiskLimits(max_order_notional=500, max_qty_eth=1))
        oms = OrderManagementSystem(broker, risk, live_orders=False)
        risk.bind_oms(oms)
        oms.positions["ETH/USD"] = OpenPosition("ETH/USD", qty=0.01, avg_entry_price=1900)
        report = oms.hard_kill_switch_flatten_all()
        self.assertEqual(report["flattened"], 1)
        self.assertEqual(oms.positions, {})
        self.assertTrue(oms._kill_switch)


class TestOmsDryRun(unittest.TestCase):
    def test_dry_run_rejects_submit(self):
        broker = _mock_broker()
        risk = RiskManager("u1", limits=RiskLimits(max_order_notional=500))
        oms = OrderManagementSystem(broker, risk, live_orders=False)
        risk.bind_oms(oms)
        intent = OrderIntent(
            "mr", "ETH/USD", "buy", qty=0.01, mark_price=3500, client_order_id="ax_dry_1"
        )
        with patch("core.oms.has_submitted_id", return_value=False):
            order = oms.submit(intent, mids={"ETH/USD": 3500})
        self.assertEqual(order.last_error, "live_orders_disabled")
        broker.submit_order.assert_not_called()


if __name__ == "__main__":
    unittest.main()
