"""
Order management system — Intent → Risk/Clamp → Alpaca → local ledger + brackets.

Institutional invariants:
- Venue inventory is reconciled into a local ledger
- Sells never exceed owned qty (clamp / reject)
- Fills attach TP/SL brackets evaluated independently of strategies
- Kill switch cancels orders AND flattens all positions to zero
"""

from __future__ import annotations

import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional

from core.alpaca_broker import AlpacaBroker, AlpacaBrokerError
from utils.logger import log_event
from utils.audit_ledger import audit_event
from utils.order_ids import (
    has_submitted_id,
    make_client_order_id,
    record_submitted_id,
)
from utils import round_trips


class OrderState(str, Enum):
    NEW = "NEW"
    RISK_PASSED = "RISK_PASSED"
    SUBMITTED = "SUBMITTED"
    FILLED = "FILLED"
    PARTIAL = "PARTIAL"
    REJECTED = "REJECTED"
    CANCELED = "CANCELED"


@dataclass
class OrderIntent:
    strategy_id: str
    symbol: str
    side: str
    qty: float
    order_type: str = "market"
    limit_price: Optional[float] = None
    time_in_force: str = "gtc"
    notional: Optional[float] = None
    client_order_id: str = field(default_factory=lambda: f"ax_{uuid.uuid4().hex[:16]}")
    mark_price: Optional[float] = None
    tp_pct: Optional[float] = None
    sl_pct: Optional[float] = None
    is_risk_exit: bool = False  # TP/SL/kill flatten — bypass strategy path


@dataclass
class OpenPosition:
    symbol: str
    qty: float
    avg_entry_price: float
    tp_price: Optional[float] = None
    sl_price: Optional[float] = None
    strategy_id: str = ""
    updated_at: float = field(default_factory=time.time)


@dataclass
class LocalOrder:
    intent: OrderIntent
    state: OrderState = OrderState.NEW
    venue_order_id: Optional[str] = None
    filled_qty: float = 0.0
    avg_px: float = 0.0
    last_error: Optional[str] = None
    venue_response: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PortfolioSnapshot:
    equity: float = 0.0
    cash: float = 0.0
    buying_power: float = 0.0
    day_pnl: float = 0.0
    positions: Dict[str, float] = field(default_factory=dict)
    open_order_count: int = 0
    trading_blocked: bool = False
    account_blocked: bool = False
    kill_switch: bool = False
    mids: Dict[str, float] = field(default_factory=dict)


def _default_tp_pct() -> float:
    return float(os.getenv("ARBITRAX_DEFAULT_TP_PCT", "0.02"))


def _default_sl_pct() -> float:
    return float(os.getenv("ARBITRAX_DEFAULT_SL_PCT", "0.01"))


class OrderManagementSystem:
    def __init__(self, broker: AlpacaBroker, risk_gate, live_orders: Optional[bool] = None):
        self.broker = broker
        self.risk = risk_gate
        env_flag = os.getenv("ARBITRAX_LIVE_ORDERS", "1").strip().lower()
        self.live_orders = live_orders if live_orders is not None else env_flag in {"1", "true", "yes"}
        self._orders: Dict[str, LocalOrder] = {}
        self.positions: Dict[str, OpenPosition] = {}
        self._lock = threading.RLock()
        self._kill_switch = False
        self._bracket_thread: Optional[threading.Thread] = None
        self._bracket_stop = threading.Event()
        self._bus = None
        self._flattening: set[str] = set()

    def set_kill_switch(self, enabled: bool) -> None:
        self._kill_switch = enabled

    def bind_market_bus(self, bus) -> None:
        self._bus = bus

    def local_qty(self, symbol: str) -> float:
        with self._lock:
            pos = self.positions.get(symbol)
            return float(pos.qty) if pos else 0.0

    def snapshot(self, mids: Optional[Dict[str, float]] = None) -> PortfolioSnapshot:
        account = self.broker.get_account()
        positions = self.broker.get_positions()
        open_orders = self.broker.get_open_orders()
        pos_map = {
            str(p.get("symbol")): float(p.get("qty") or 0.0)
            for p in positions
            if p.get("symbol")
        }
        equity = float(account.get("equity") or 0.0)
        last_equity = float(account.get("last_equity") or equity)
        return PortfolioSnapshot(
            equity=equity,
            cash=float(account.get("cash") or 0.0),
            buying_power=float(
                account.get("buying_power") or account.get("non_marginable_buying_power") or 0.0
            ),
            day_pnl=equity - last_equity,
            positions=pos_map,
            open_order_count=len(open_orders),
            trading_blocked=bool(
                account.get("trading_blocked") or account.get("trade_suspended_by_user")
            ),
            account_blocked=bool(account.get("account_blocked")),
            kill_switch=self._kill_switch,
            mids=mids or {},
        )

    def reconcile(self) -> Dict[str, Any]:
        """Venue is source of truth for qty; preserve local TP/SL when possible."""
        remote_orders = self.broker.get_open_orders()
        venue_positions = self.broker.get_positions()
        snap = self.snapshot()

        with self._lock:
            adopted = 0
            for ro in remote_orders:
                co_id = ro.get("client_order_id") or ro.get("id")
                if not co_id:
                    continue
                if co_id not in self._orders:
                    intent = OrderIntent(
                        strategy_id="reconcile",
                        symbol=str(ro.get("symbol")),
                        side=str(ro.get("side")),
                        qty=float(ro.get("qty") or 0.0),
                        client_order_id=str(co_id),
                    )
                    self._orders[str(co_id)] = LocalOrder(
                        intent=intent,
                        state=OrderState.SUBMITTED,
                        venue_order_id=str(ro.get("id")),
                        venue_response=ro,
                    )
                    adopted += 1

            venue_map: Dict[str, Dict[str, Any]] = {
                str(p.get("symbol")): p for p in venue_positions if p.get("symbol")
            }
            for sym in list(self.positions.keys()):
                if sym not in venue_map:
                    self.positions.pop(sym, None)

            for sym, p in venue_map.items():
                qty = abs(float(p.get("qty") or 0.0))
                avg = float(p.get("avg_entry_price") or 0.0)
                if qty <= 1e-12:
                    self.positions.pop(sym, None)
                    continue
                existing = self.positions.get(sym)
                if existing:
                    existing.qty = qty
                    if avg > 0:
                        existing.avg_entry_price = avg
                    existing.updated_at = time.time()
                else:
                    self.positions[sym] = OpenPosition(
                        symbol=sym,
                        qty=qty,
                        avg_entry_price=avg if avg > 0 else 0.0,
                        strategy_id="reconcile",
                    )

            local_pos = {s: pos.qty for s, pos in self.positions.items()}

        log_event(
            "OMS_RECONCILE",
            f"adopted={adopted} open_orders={snap.open_order_count} "
            f"local_positions={len(local_pos)} equity={snap.equity:.2f}",
        )
        audit_event(
            "RECONCILE",
            reason="bootstrap_or_manual",
            qty=len(local_pos),
        )
        return {
            "adopted": adopted,
            "open_orders": snap.open_order_count,
            "equity": snap.equity,
            "positions": local_pos,
            "day_pnl": snap.day_pnl,
        }

    def clamp_sell_intent(self, intent: OrderIntent, snap: Optional[PortfolioSnapshot] = None) -> OrderIntent:
        """Mutate sell qty down to owned inventory; leave buys untouched."""
        if intent.side != "sell":
            return intent
        local = self.local_qty(intent.symbol)
        venue = float(snap.positions.get(intent.symbol, 0.0)) if snap is not None else 0.0
        owned = max(local, venue)
        if owned <= 1e-12:
            intent.qty = 0.0
            return intent
        if intent.qty > owned + 1e-12:
            previous = intent.qty
            log_event(
                "RISK_CLAMP",
                f"Sell {intent.symbol} requested={intent.qty} clamped_to={owned}",
            )
            audit_event(
                "ORDER_CLAMPED",
                client_order_id=intent.client_order_id,
                strategy=intent.strategy_id,
                symbol=intent.symbol,
                side=intent.side,
                qty=owned,
                clamped_from_qty=previous,
                reason="inventory_clamp",
            )
            intent.qty = owned
        return intent

    def apply_fill(
        self,
        symbol: str,
        side: str,
        fill_qty: float,
        fill_price: float,
        intent: OrderIntent,
    ) -> None:
        """Authoritative local ledger mutation after a confirmed fill."""
        if fill_qty <= 0 or fill_price <= 0:
            return
        with self._lock:
            side = side.lower()
            if side == "buy":
                current = self.positions.get(symbol)
                if current:
                    total_cost = (current.qty * current.avg_entry_price) + (fill_qty * fill_price)
                    new_qty = current.qty + fill_qty
                    current.qty = new_qty
                    current.avg_entry_price = total_cost / new_qty if new_qty > 0 else fill_price
                    current.updated_at = time.time()
                    if not intent.is_risk_exit:
                        self._attach_brackets(current, fill_price, intent)
                else:
                    pos = OpenPosition(
                        symbol=symbol,
                        qty=fill_qty,
                        avg_entry_price=fill_price,
                        strategy_id=intent.strategy_id,
                    )
                    if not intent.is_risk_exit:
                        self._attach_brackets(pos, fill_price, intent)
                    self.positions[symbol] = pos
                    current = pos
                log_event(
                    "LEDGER_UPDATE",
                    f"LONG {symbol} qty={current.qty} avg={current.avg_entry_price} "
                    f"tp={current.tp_price} sl={current.sl_price}",
                )
                if not intent.is_risk_exit:
                    try:
                        round_trips.record_entry(
                            strategy=intent.strategy_id,
                            symbol=symbol,
                            qty=fill_qty,
                            entry_px=fill_price,
                            entry_mid=intent.mark_price,
                            client_order_id=intent.client_order_id,
                        )
                    except Exception:
                        pass
            elif side == "sell":
                current = self.positions.get(symbol)
                if not current:
                    return
                remaining = current.qty - fill_qty
                try:
                    round_trips.record_exit(
                        symbol=symbol,
                        qty=fill_qty,
                        exit_px=fill_price,
                        exit_mid=intent.mark_price,
                        exit_reason=intent.strategy_id if intent.is_risk_exit else "strategy_sell",
                        client_order_id=intent.client_order_id,
                    )
                except Exception:
                    pass
                if remaining <= 1e-8:
                    self.positions.pop(symbol, None)
                    self._flattening.discard(symbol)
                    log_event("LEDGER_UPDATE", f"FLAT {symbol}")
                else:
                    current.qty = remaining
                    current.updated_at = time.time()
                    log_event("LEDGER_UPDATE", f"REDUCED {symbol} qty={current.qty}")

    def _attach_brackets(self, pos: OpenPosition, fill_price: float, intent: OrderIntent) -> None:
        tp_pct = intent.tp_pct if intent.tp_pct is not None else _default_tp_pct()
        sl_pct = intent.sl_pct if intent.sl_pct is not None else _default_sl_pct()
        if tp_pct and tp_pct > 0:
            pos.tp_price = fill_price * (1.0 + tp_pct)
        if sl_pct and sl_pct > 0:
            pos.sl_price = fill_price * (1.0 - sl_pct)

    def submit(self, intent: OrderIntent, mids: Optional[Dict[str, float]] = None) -> LocalOrder:
        order = LocalOrder(intent=intent)
        with self._lock:
            self._orders[intent.client_order_id] = order
            kill = self._kill_switch

        audit_event(
            "ORDER_INTENT",
            client_order_id=intent.client_order_id,
            strategy=intent.strategy_id,
            symbol=intent.symbol,
            side=intent.side,
            qty=intent.qty,
            mark_mid=intent.mark_price,
            kill_switch=kill,
            risk_exit=intent.is_risk_exit,
        )

        if kill and not intent.is_risk_exit:
            order.state = OrderState.REJECTED
            order.last_error = "kill_switch"
            log_event("ORDER_REJECTED", "kill_switch")
            audit_event(
                "ORDER_REJECTED",
                client_order_id=intent.client_order_id,
                reason="kill_switch",
                symbol=intent.symbol,
                side=intent.side,
                qty=intent.qty,
            )
            return order

        # Idempotency: local durable store
        if has_submitted_id(intent.client_order_id) and not intent.is_risk_exit:
            order.state = OrderState.REJECTED
            order.last_error = "duplicate_client_order_id"
            log_event("ORDER_REJECTED", f"duplicate {intent.client_order_id}")
            audit_event(
                "ORDER_REJECTED",
                client_order_id=intent.client_order_id,
                reason="duplicate_client_order_id",
                symbol=intent.symbol,
            )
            return order

        # Idempotency: venue may already have this client_order_id (restart)
        if not intent.is_risk_exit:
            try:
                existing = self.broker.get_order_by_client_id(intent.client_order_id)
            except Exception as exc:
                existing = None
                log_event("ORDER_LOOKUP_ERROR", str(exc))
            if existing:
                order.venue_order_id = str(existing.get("id"))
                order.venue_response = existing
                status = str(existing.get("status", "")).lower()
                order.filled_qty = float(existing.get("filled_qty") or 0.0)
                order.avg_px = float(existing.get("filled_avg_price") or 0.0 or 0)
                if status == "filled":
                    order.state = OrderState.FILLED
                elif status == "partially_filled":
                    order.state = OrderState.PARTIAL
                elif status in {"new", "accepted", "pending_new", "held"}:
                    order.state = OrderState.SUBMITTED
                else:
                    order.state = OrderState.CANCELED
                record_submitted_id(
                    intent.client_order_id,
                    {"venue_order_id": order.venue_order_id, "adopted": True},
                )
                audit_event(
                    "ORDER_ACK",
                    client_order_id=intent.client_order_id,
                    venue_order_id=order.venue_order_id,
                    reason="adopted_existing",
                    symbol=intent.symbol,
                    side=intent.side,
                    qty=intent.qty,
                )
                log_event("ORDER_ADOPTED", f"{intent.client_order_id} -> {order.venue_order_id}")
                return order

        try:
            snap = self.snapshot(mids=mids)
        except Exception as exc:
            order.state = OrderState.REJECTED
            order.last_error = f"snapshot_failed:{exc}"
            log_event("ORDER_REJECTED", order.last_error)
            audit_event(
                "ORDER_REJECTED",
                client_order_id=intent.client_order_id,
                reason=order.last_error,
            )
            return order

        self.clamp_sell_intent(intent, snap)
        if intent.side == "sell" and intent.qty <= 1e-12:
            order.state = OrderState.REJECTED
            order.last_error = "no_inventory"
            log_event("ORDER_REJECTED", f"{intent.symbol} no_inventory")
            audit_event(
                "ORDER_REJECTED",
                client_order_id=intent.client_order_id,
                reason="no_inventory",
                symbol=intent.symbol,
            )
            return order

        decision = self.risk.pre_trade(intent, snap)
        if not decision.allowed:
            order.state = OrderState.REJECTED
            order.last_error = decision.reason
            log_event("ORDER_REJECTED", f"{intent.client_order_id} {decision.reason}")
            audit_event(
                "ORDER_REJECTED",
                client_order_id=intent.client_order_id,
                reason=decision.reason,
                symbol=intent.symbol,
                side=intent.side,
                qty=intent.qty,
            )
            return order

        order.state = OrderState.RISK_PASSED

        if not self.live_orders:
            order.state = OrderState.REJECTED
            order.last_error = "live_orders_disabled"
            log_event("ORDER_DRY_RUN", f"{intent}")
            audit_event(
                "ORDER_REJECTED",
                client_order_id=intent.client_order_id,
                reason="live_orders_disabled",
            )
            return order

        try:
            resp = self.broker.submit_order(
                symbol=intent.symbol,
                side=intent.side,
                qty=intent.qty,
                order_type=intent.order_type,
                time_in_force=intent.time_in_force,
                limit_price=intent.limit_price,
                client_order_id=intent.client_order_id,
                notional=intent.notional,
            )
        except AlpacaBrokerError as exc:
            order.state = OrderState.REJECTED
            order.last_error = str(exc)
            log_event("ORDER_SUBMIT_FAIL", str(exc))
            audit_event(
                "ORDER_REJECTED",
                client_order_id=intent.client_order_id,
                reason=str(exc),
            )
            return order

        order.venue_order_id = str(resp.get("id"))
        order.venue_response = resp
        order.state = OrderState.SUBMITTED
        record_submitted_id(
            intent.client_order_id,
            {
                "venue_order_id": order.venue_order_id,
                "symbol": intent.symbol,
                "side": intent.side,
                "qty": intent.qty,
            },
        )
        log_event(
            "ORDER_SUBMITTED",
            {
                "client_order_id": intent.client_order_id,
                "venue_id": order.venue_order_id,
                "symbol": intent.symbol,
                "side": intent.side,
                "qty": intent.qty,
                "strategy": intent.strategy_id,
                "risk_exit": intent.is_risk_exit,
            },
        )
        audit_event(
            "ORDER_SUBMITTED",
            client_order_id=intent.client_order_id,
            venue_order_id=order.venue_order_id,
            strategy=intent.strategy_id,
            symbol=intent.symbol,
            side=intent.side,
            qty=intent.qty,
            mark_mid=intent.mark_price,
        )

        if order.venue_order_id:
            try:
                final = self.broker.wait_order_terminal(order.venue_order_id, timeout_s=12.0)
                order.venue_response = final
                status = str(final.get("status", "")).lower()
                order.filled_qty = float(final.get("filled_qty") or 0.0)
                order.avg_px = float(final.get("filled_avg_price") or 0.0 or 0)
                if status == "filled":
                    order.state = OrderState.FILLED
                    self.apply_fill(
                        intent.symbol,
                        intent.side,
                        order.filled_qty,
                        order.avg_px or intent.mark_price or 0.0,
                        intent,
                    )
                    slip = None
                    if intent.mark_price and order.avg_px:
                        slip = (order.avg_px - intent.mark_price) / intent.mark_price * 1e4
                    log_event(
                        "TRADE_FILLED",
                        {
                            "id": intent.client_order_id,
                            "symbol": intent.symbol,
                            "side": intent.side,
                            "amount": order.filled_qty,
                            "price": order.avg_px,
                            "strategy": intent.strategy_id,
                            "exchange": "alpaca_paper",
                            "status": "executed",
                            "exposure": round(order.filled_qty * (order.avg_px or 0.0), 4),
                        },
                    )
                    audit_event(
                        "TRADE_FILLED",
                        client_order_id=intent.client_order_id,
                        venue_order_id=order.venue_order_id,
                        strategy=intent.strategy_id,
                        symbol=intent.symbol,
                        side=intent.side,
                        qty=order.filled_qty,
                        fill_px=order.avg_px,
                        mark_mid=intent.mark_price,
                        slippage_bps=slip,
                        tp=getattr(self.positions.get(intent.symbol), "tp_price", None),
                        sl=getattr(self.positions.get(intent.symbol), "sl_price", None),
                    )
                elif status == "partially_filled":
                    order.state = OrderState.PARTIAL
                    if order.filled_qty > 0 and order.avg_px > 0:
                        self.apply_fill(
                            intent.symbol,
                            intent.side,
                            order.filled_qty,
                            order.avg_px,
                            intent,
                        )
                elif status in {"canceled", "expired", "rejected"}:
                    order.state = (
                        OrderState.REJECTED if status == "rejected" else OrderState.CANCELED
                    )
                    order.last_error = status
                    audit_event(
                        "ORDER_REJECTED",
                        client_order_id=intent.client_order_id,
                        venue_order_id=order.venue_order_id,
                        reason=status,
                    )
            except Exception as exc:
                log_event("ORDER_POLL_ERROR", str(exc))
        return order

    def evaluate_brackets(self, prices: Optional[Dict[str, float]] = None) -> int:
        """
        Independent TP/SL evaluator. Returns number of exits triggered.
        Safe to call from engine loop or bracket monitor thread.
        """
        triggered = 0
        price_map = dict(prices or {})
        if self._bus is not None:
            with self._lock:
                symbols = list(self.positions.keys())
            for sym in symbols:
                if sym in price_map:
                    continue
                q = self._bus.get_quote(sym)
                if q and q.bid > 0 and q.ask > 0:
                    price_map[sym] = (q.bid + q.ask) / 2.0

        with self._lock:
            items = list(self.positions.items())

        for symbol, pos in items:
            px = price_map.get(symbol)
            if px is None or px <= 0:
                continue
            if symbol in self._flattening:
                continue
            if pos.tp_price and px >= pos.tp_price:
                log_event(
                    "BRACKET_TP",
                    f"{symbol} px={px} tp={pos.tp_price} qty={pos.qty}",
                )
                audit_event(
                    "BRACKET_TP",
                    symbol=symbol,
                    qty=pos.qty,
                    mark_mid=px,
                    tp=pos.tp_price,
                )
                self._execute_emergency_flatten(symbol, pos.qty, reason="take_profit")
                triggered += 1
            elif pos.sl_price and px <= pos.sl_price:
                log_event(
                    "BRACKET_SL",
                    f"{symbol} px={px} sl={pos.sl_price} qty={pos.qty}",
                )
                audit_event(
                    "BRACKET_SL",
                    symbol=symbol,
                    qty=pos.qty,
                    mark_mid=px,
                    sl=pos.sl_price,
                )
                self._execute_emergency_flatten(symbol, pos.qty, reason="stop_loss")
                triggered += 1
        return triggered

    def start_bracket_monitor(self, bus=None, interval_s: float = 0.5) -> None:
        if bus is not None:
            self._bus = bus
        if self._bracket_thread and self._bracket_thread.is_alive():
            return
        self._bracket_stop.clear()

        def _loop():
            while not self._bracket_stop.is_set():
                try:
                    if not self._kill_switch:
                        self.evaluate_brackets()
                except Exception as exc:
                    log_event("BRACKET_MONITOR_ERROR", str(exc))
                self._bracket_stop.wait(interval_s)

        self._bracket_thread = threading.Thread(
            target=_loop, name="oms-bracket-monitor", daemon=True
        )
        self._bracket_thread.start()
        log_event("BRACKET_MONITOR_START", f"interval_s={interval_s}")

    def stop_bracket_monitor(self, timeout: float = 2.0) -> None:
        self._bracket_stop.set()
        if self._bracket_thread:
            self._bracket_thread.join(timeout=timeout)

    def cancel_all(self) -> None:
        try:
            self.broker.cancel_all()
            log_event("OMS_CANCEL_ALL", "ok")
        except Exception as exc:
            log_event("OMS_CANCEL_ALL_ERROR", str(exc))

    def hard_kill_switch_flatten_all(self) -> Dict[str, Any]:
        """Cancel open orders and market-sell every position to flat."""
        log_event("KILL_SWITCH_FLATTEN", "Initiating systemic liquidation")
        audit_event("KILL_SWITCH", reason="hard_kill_switch_flatten_all", kill_switch=True)
        self._kill_switch = True
        self.cancel_all()
        audit_event("FLATTEN", reason="cancel_all_open_orders")

        # Prefer venue inventory (authoritative)
        try:
            venue_positions = self.broker.get_positions()
        except Exception as exc:
            log_event("KILL_SWITCH_POSITIONS_ERROR", str(exc))
            venue_positions = []

        results = []
        symbols_qty: Dict[str, float] = {}
        for p in venue_positions:
            sym = str(p.get("symbol") or "")
            qty = abs(float(p.get("qty") or 0.0))
            if sym and qty > 1e-12:
                symbols_qty[sym] = qty
        with self._lock:
            for sym, pos in self.positions.items():
                symbols_qty[sym] = max(symbols_qty.get(sym, 0.0), pos.qty)

        for sym, qty in symbols_qty.items():
            results.append(self._execute_emergency_flatten(sym, qty, reason="kill_switch"))

        with self._lock:
            self.positions.clear()
            self._flattening.clear()

        log_event("KILL_SWITCH_COMPLETE", f"flattened={len(results)}")
        return {"flattened": len(results), "results": [r.state.value for r in results]}

    def _execute_emergency_flatten(self, symbol: str, qty: float, reason: str) -> LocalOrder:
        qty = float(qty)
        if qty <= 1e-12:
            intent = OrderIntent(
                strategy_id=reason,
                symbol=symbol,
                side="sell",
                qty=0.0,
                is_risk_exit=True,
            )
            order = LocalOrder(intent=intent, state=OrderState.REJECTED, last_error="zero_qty")
            return order

        with self._lock:
            if symbol in self._flattening:
                intent = OrderIntent(
                    strategy_id=reason,
                    symbol=symbol,
                    side="sell",
                    qty=qty,
                    is_risk_exit=True,
                )
                return LocalOrder(intent=intent, state=OrderState.REJECTED, last_error="flatten_in_flight")
            self._flattening.add(symbol)

        mid = None
        if self._bus is not None:
            q = self._bus.get_quote(symbol)
            if q and q.bid > 0 and q.ask > 0:
                mid = (q.bid + q.ask) / 2.0

        intent = OrderIntent(
            strategy_id=reason,
            symbol=symbol,
            side="sell",
            qty=qty,
            mark_price=mid,
            is_risk_exit=True,
            tp_pct=None,
            sl_pct=None,
        )
        try:
            return self._submit_risk_exit(intent, mids={symbol: mid} if mid else None)
        finally:
            with self._lock:
                pos = self.positions.get(symbol)
                if pos is None or pos.qty <= 1e-8:
                    self._flattening.discard(symbol)

    def _submit_risk_exit(
        self, intent: OrderIntent, mids: Optional[Dict[str, float]] = None
    ) -> LocalOrder:
        """Direct market sell for TP/SL/kill — still clamps to inventory, still live-gated."""
        with self._lock:
            order = LocalOrder(intent=intent)
            self._orders[intent.client_order_id] = order
            try:
                snap = self.snapshot(mids=mids)
            except Exception as exc:
                order.state = OrderState.REJECTED
                order.last_error = f"snapshot_failed:{exc}"
                return order

            self.clamp_sell_intent(intent, snap)
            if intent.qty <= 1e-12:
                order.state = OrderState.REJECTED
                order.last_error = "no_inventory"
                return order

            if not self.live_orders:
                order.state = OrderState.REJECTED
                order.last_error = "live_orders_disabled"
                # Still clear local ledger on dry-run kill for testability
                if intent.strategy_id == "kill_switch":
                    self.positions.pop(intent.symbol, None)
                return order

            try:
                resp = self.broker.submit_order(
                    symbol=intent.symbol,
                    side="sell",
                    qty=intent.qty,
                    order_type="market",
                    time_in_force="gtc",
                    client_order_id=intent.client_order_id,
                )
            except AlpacaBrokerError as exc:
                order.state = OrderState.REJECTED
                order.last_error = str(exc)
                log_event("FLATTEN_FAIL", str(exc))
                return order

            order.venue_order_id = str(resp.get("id"))
            order.venue_response = resp
            order.state = OrderState.SUBMITTED
            log_event(
                "FLATTEN_SUBMITTED",
                {
                    "symbol": intent.symbol,
                    "qty": intent.qty,
                    "reason": intent.strategy_id,
                    "venue_id": order.venue_order_id,
                },
            )
            if order.venue_order_id:
                try:
                    final = self.broker.wait_order_terminal(order.venue_order_id, timeout_s=20.0)
                    order.venue_response = final
                    status = str(final.get("status", "")).lower()
                    order.filled_qty = float(final.get("filled_qty") or 0.0)
                    order.avg_px = float(final.get("filled_avg_price") or 0.0 or 0)
                    if status in {"filled", "partially_filled"} and order.filled_qty > 0:
                        order.state = (
                            OrderState.FILLED if status == "filled" else OrderState.PARTIAL
                        )
                        self.apply_fill(
                            intent.symbol,
                            "sell",
                            order.filled_qty,
                            order.avg_px or intent.mark_price or 0.0,
                            intent,
                        )
                    else:
                        order.state = OrderState.REJECTED
                        order.last_error = status or "flatten_incomplete"
                except Exception as exc:
                    order.last_error = str(exc)
                    log_event("FLATTEN_POLL_ERROR", str(exc))
            return order


def signal_to_intent(
    strategy_name: str,
    signal: Dict[str, Any],
    signal_key: Optional[str] = None,
) -> Optional[OrderIntent]:
    """Map strategy dict → OrderIntent. Returns None for non-executable signals."""
    if not isinstance(signal, dict):
        return None
    sig = str(signal.get("signal", "")).lower()
    if sig in {"hold", "error", "allocate", "warming_up"}:
        return None
    side = str(signal.get("side", "")).lower()
    if side not in {"buy", "sell"}:
        return None
    symbol = str(signal.get("symbol") or "")
    if not symbol or ">" in symbol or " vs " in symbol:
        return None
    qty = float(signal.get("amount") or signal.get("qty") or 0.0)
    price = signal.get("price")
    mark = float(price) if price is not None else None
    if qty <= 0:
        return None

    tp = signal.get("tp_pct")
    sl = signal.get("sl_pct")
    tp_pct = float(tp) if tp is not None else _default_tp_pct()
    sl_pct = float(sl) if sl is not None else _default_sl_pct()

    key = signal_key or str(signal.get("bar_ts") or signal.get("signal_key") or int(time.time() // 900))
    client_order_id = make_client_order_id(strategy_name, symbol, side, key)

    return OrderIntent(
        strategy_id=strategy_name,
        symbol=symbol,
        side=side,
        qty=qty,
        order_type="market",
        time_in_force="gtc",
        mark_price=mark,
        tp_pct=tp_pct if side == "buy" else None,
        sl_pct=sl_pct if side == "buy" else None,
        client_order_id=client_order_id,
    )
