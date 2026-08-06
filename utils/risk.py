"""Deterministic pre-trade risk with inventory-aware sell guards."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

from utils.logger import log_event

if TYPE_CHECKING:
    from core.oms import OrderIntent, PortfolioSnapshot


@dataclass
class RiskDecision:
    allowed: bool
    reason: str = ""


@dataclass
class RiskLimits:
    max_order_notional: float = 250.0
    max_symbol_position_notional: float = 1000.0
    max_gross_exposure: float = 5000.0
    max_daily_loss: float = 150.0
    max_open_orders: int = 20
    max_qty_btc: float = 0.01
    max_qty_eth: float = 0.05
    max_qty_default: float = 5.0
    min_buying_power: float = 25.0


def _limits_from_env() -> RiskLimits:
    return RiskLimits(
        max_order_notional=float(os.getenv("ARBITRAX_MAX_ORDER_NOTIONAL", "250")),
        max_symbol_position_notional=float(os.getenv("ARBITRAX_MAX_SYMBOL_NOTIONAL", "1000")),
        max_gross_exposure=float(os.getenv("ARBITRAX_MAX_GROSS_EXPOSURE", "5000")),
        max_daily_loss=float(os.getenv("ARBITRAX_MAX_DAILY_LOSS", "150")),
        max_open_orders=int(os.getenv("ARBITRAX_MAX_OPEN_ORDERS", "20")),
        max_qty_btc=float(os.getenv("ARBITRAX_MAX_QTY_BTC", "0.01")),
        max_qty_eth=float(os.getenv("ARBITRAX_MAX_QTY_ETH", "0.05")),
        max_qty_default=float(os.getenv("ARBITRAX_MAX_QTY_DEFAULT", "5")),
        min_buying_power=float(os.getenv("ARBITRAX_MIN_BUYING_POWER", "25")),
    )


class RiskManager:
    """Engine + OMS risk gate. No random PnL. Inventory clamp lives in OMS."""

    def __init__(self, user_id: str, limits: Optional[RiskLimits] = None, oms=None):
        self.user_id = user_id
        self.limits = limits or _limits_from_env()
        self.oms = oms
        self.daily_loss_limit = -abs(self.limits.max_daily_loss)
        self.strategy_drawdown_limit = 0.15
        self.max_exposure_per_trade = 0.05

    def bind_oms(self, oms) -> None:
        self.oms = oms

    def daily_limit_ok(self) -> bool:
        if self.oms is None:
            return True
        try:
            snap = self.oms.snapshot()
        except Exception as exc:
            log_event("RISK_SNAPSHOT_ERROR", str(exc))
            return False
        if snap.day_pnl <= -abs(self.limits.max_daily_loss):
            log_event(
                "RISK_LIMIT",
                f"User {self.user_id} daily loss {snap.day_pnl:.2f} <= -{self.limits.max_daily_loss}",
            )
            return False
        if snap.trading_blocked or snap.account_blocked or snap.kill_switch:
            log_event("RISK_LIMIT", "Account/trading blocked or kill switch engaged")
            return False
        return True

    def strategy_allowed(self, strategy_name: str) -> bool:
        if self.oms is not None and getattr(self.oms, "_kill_switch", False):
            return False
        return True

    def evaluate_trade(self, trade_result: dict) -> bool:
        if not isinstance(trade_result, dict):
            return False
        if trade_result.get("signal") in {"hold", "error", "allocate"}:
            return False
        side = str(trade_result.get("side", "")).lower()
        if side and side not in {"buy", "sell"}:
            return False
        return True

    def owned_qty(self, symbol: str, snap: "PortfolioSnapshot") -> float:
        local = 0.0
        if self.oms is not None:
            try:
                local = float(self.oms.local_qty(symbol))
            except Exception:
                local = 0.0
        venue = float(snap.positions.get(symbol, 0.0))
        return max(local, venue)

    def pre_trade(self, intent: "OrderIntent", snap: "PortfolioSnapshot") -> RiskDecision:
        if snap.kill_switch and not getattr(intent, "is_risk_exit", False):
            return RiskDecision(False, "kill_switch")
        if snap.account_blocked or snap.trading_blocked:
            return RiskDecision(False, "account_blocked")
        if snap.open_order_count >= self.limits.max_open_orders and not getattr(
            intent, "is_risk_exit", False
        ):
            return RiskDecision(False, "max_open_orders")
        if snap.day_pnl <= -abs(self.limits.max_daily_loss) and not getattr(
            intent, "is_risk_exit", False
        ):
            return RiskDecision(False, "max_daily_loss")

        # Inventory: reject naked sells (OMS clamps first; this is the hard gate)
        if intent.side == "sell":
            owned = self.owned_qty(intent.symbol, snap)
            if owned <= 1e-12:
                log_event(
                    "RISK_REJECT",
                    f"Attempted sell {intent.symbol} with zero inventory",
                )
                return RiskDecision(False, "no_inventory")
            if intent.qty > owned + 1e-9:
                # Should already be clamped; fail closed if not
                return RiskDecision(False, f"sell_exceeds_inventory:{intent.qty}>{owned}")

        mark = intent.mark_price or snap.mids.get(intent.symbol)
        if mark is None or mark <= 0:
            mark = 0.0

        notional = float(intent.notional) if intent.notional else abs(intent.qty * (mark or 0.0))
        if (
            mark > 0
            and notional > self.limits.max_order_notional
            and not getattr(intent, "is_risk_exit", False)
        ):
            return RiskDecision(False, f"fat_finger_notional:{notional:.2f}")

        max_qty = self._max_qty_for_symbol(intent.symbol)
        if intent.qty > max_qty and not getattr(intent, "is_risk_exit", False):
            return RiskDecision(False, f"max_qty:{intent.qty}>{max_qty}")

        if intent.side == "buy" and snap.buying_power < self.limits.min_buying_power:
            return RiskDecision(False, "insufficient_buying_power")

        if not getattr(intent, "is_risk_exit", False):
            signed = intent.qty if intent.side == "buy" else -intent.qty
            new_pos = snap.positions.get(intent.symbol, 0.0) + signed
            if mark > 0 and abs(new_pos) * mark > self.limits.max_symbol_position_notional:
                return RiskDecision(False, "max_symbol_position")

            gross = sum(
                abs(q) * (snap.mids.get(sym) or mark or 0.0) for sym, q in snap.positions.items()
            )
            if mark > 0 and intent.side == "buy":
                gross += notional
            if gross > self.limits.max_gross_exposure:
                return RiskDecision(False, "max_gross_exposure")

        return RiskDecision(True)

    def _max_qty_for_symbol(self, symbol: str) -> float:
        s = symbol.upper()
        if s.startswith("BTC"):
            return self.limits.max_qty_btc
        if s.startswith("ETH"):
            return self.limits.max_qty_eth
        return self.limits.max_qty_default
