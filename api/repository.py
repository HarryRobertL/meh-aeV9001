from datetime import datetime, timezone
import time
from typing import Any, Callable, Optional, TypeVar

from sqlalchemy import desc, func, select
from sqlalchemy.exc import OperationalError

from api.config import (
    get_db_retry_attempts,
    get_db_retry_backoff_ms,
    get_risk_max_daily_loss,
    get_risk_max_notional_per_trade,
    get_risk_max_open_trades,
    get_risk_max_warnings_before_halt,
    get_slo_error_budget_percent,
    get_slo_p95_latency_ms,
)
from api.database import get_db_session
from api.models import (
    Base,
    EngineEventRecord,
    EngineLifecycleRecord,
    LiveTradeRecord,
    PatriciaStateHistoryRecord,
    RequestMetricRecord,
    RiskIncidentRecord,
    RiskPolicyRecord,
    StrategyStateChangeRecord,
    StrategyStateRecord,
    TradeLogRecord,
)
from api.schemas import EngineMetrics, LiveTrade, PatriciaState, RiskPolicy, RiskPolicyPatch, SloStatus, StrategyStatus, TradeLog, WsEvent


def init_db(engine) -> None:
    Base.metadata.create_all(bind=engine)


class Persistence:
    def __init__(self) -> None:
        self._retry_attempts = get_db_retry_attempts()
        self._retry_backoff_ms = get_db_retry_backoff_ms()

    T = TypeVar("T")

    def _with_retry(self, operation: Callable[[], T]) -> T:
        last_error: Exception | None = None
        for attempt in range(1, self._retry_attempts + 1):
            try:
                return operation()
            except OperationalError as exc:
                last_error = exc
                if attempt >= self._retry_attempts:
                    raise
                time.sleep((self._retry_backoff_ms * attempt) / 1000.0)
        if last_error:
            raise last_error
        raise RuntimeError("DB operation failed without exception")

    def record_event(self, event: WsEvent, severity: str = "info") -> int:
        def _op() -> int:
            with get_db_session() as db:
                row = EngineEventRecord(
                    event_id=event.id,
                    event_type=event.type,
                    severity=severity,
                    payload=event.model_dump(mode="json"),
                    created_at=event.timestamp,
                )
                db.add(row)
                db.flush()
                return row.id

        return self._with_retry(_op)

    def get_events_after(self, cursor: int, limit: int = 200) -> list[tuple[int, WsEvent]]:
        def _op() -> list[tuple[int, WsEvent]]:
            with get_db_session() as db:
                stmt = (
                    select(EngineEventRecord)
                    .where(EngineEventRecord.id > cursor)
                    .order_by(EngineEventRecord.id.asc())
                    .limit(limit)
                )
                rows = db.execute(stmt).scalars().all()

                out: list[tuple[int, WsEvent]] = []
                for row in rows:
                    payload = row.payload
                    try:
                        event = WsEvent.model_validate(payload)
                        event.sequence = row.id
                        out.append((row.id, event))
                    except Exception:
                        continue
                return out

        return self._with_retry(_op)

    def upsert_live_trade(self, trade: LiveTrade) -> None:
        def _op() -> None:
            with get_db_session() as db:
                row = db.execute(select(LiveTradeRecord).where(LiveTradeRecord.trade_id == trade.id)).scalar_one_or_none()
                if row is None:
                    row = LiveTradeRecord(
                        trade_id=trade.id,
                        symbol=trade.symbol,
                        strategy=trade.strategy,
                        side=trade.side,
                        status=trade.status,
                        entry_price=trade.entry_price,
                        size=trade.size,
                        exchange=trade.exchange,
                        latency_ms=trade.latency_ms,
                        timestamp=trade.timestamp,
                        updated_at=trade.updated_at or trade.timestamp,
                    )
                    db.add(row)
                else:
                    row.symbol = trade.symbol
                    row.strategy = trade.strategy
                    row.side = trade.side
                    row.status = trade.status
                    row.entry_price = trade.entry_price
                    row.size = trade.size
                    row.exchange = trade.exchange
                    row.latency_ms = trade.latency_ms
                    row.timestamp = trade.timestamp
                    row.updated_at = trade.updated_at or datetime.now(timezone.utc)

        self._with_retry(_op)

    def insert_trade_log(self, trade: TradeLog) -> None:
        def _op() -> None:
            with get_db_session() as db:
                row = TradeLogRecord(
                    trade_id=trade.id,
                    symbol=trade.symbol,
                    strategy=trade.strategy,
                    side=trade.side,
                    result=trade.result,
                    pnl=trade.pnl,
                    opened_at=trade.opened_at,
                    closed_at=trade.closed_at,
                    entry_price=trade.entry_price,
                    size=trade.size,
                    exchange=trade.exchange,
                    latency_ms=trade.latency_ms,
                    execution_duration_ms=trade.execution_duration_ms,
                    balance_after=trade.balance_after,
                    raw_event=trade.raw_event,
                )
                db.add(row)

        self._with_retry(_op)

    def get_live_trades(self, limit: int = 100) -> list[LiveTrade]:
        def _op() -> list[LiveTrade]:
            with get_db_session() as db:
                stmt = select(LiveTradeRecord).order_by(desc(LiveTradeRecord.timestamp)).limit(limit)
                rows = db.execute(stmt).scalars().all()
                return [
                    LiveTrade(
                        id=row.trade_id,
                        symbol=row.symbol,
                        strategy=row.strategy,
                        side=row.side,
                        status=row.status,
                        entry_price=row.entry_price,
                        size=row.size,
                        exchange=row.exchange,
                        latency_ms=row.latency_ms,
                        timestamp=row.timestamp,
                        updated_at=row.updated_at,
                    )
                    for row in rows
                ]

        return self._with_retry(_op)

    def get_trade_logs(self, limit: int = 500) -> list[TradeLog]:
        def _op() -> list[TradeLog]:
            with get_db_session() as db:
                stmt = select(TradeLogRecord).order_by(desc(TradeLogRecord.opened_at)).limit(limit)
                rows = db.execute(stmt).scalars().all()
                return [
                    TradeLog(
                        id=row.trade_id,
                        symbol=row.symbol,
                        strategy=row.strategy,
                        side=row.side,
                        result=row.result,
                        pnl=row.pnl,
                        opened_at=row.opened_at,
                        closed_at=row.closed_at,
                        entry_price=row.entry_price,
                        size=row.size,
                        exchange=row.exchange,
                        latency_ms=row.latency_ms,
                        execution_duration_ms=row.execution_duration_ms,
                        balance_after=row.balance_after,
                        raw_event=row.raw_event,
                    )
                    for row in rows
                ]

        return self._with_retry(_op)

    def record_patricia_state(self, state: PatriciaState) -> None:
        def _op() -> None:
            with get_db_session() as db:
                row = PatriciaStateHistoryRecord(
                    state=state.state,
                    current_focus=state.current_focus,
                    active_modules=state.active_modules,
                    last_decision=state.last_decision,
                    confidence=state.confidence,
                    updated_at=state.updated_at,
                )
                db.add(row)

        self._with_retry(_op)

    def get_latest_patricia_state(self) -> Optional[PatriciaState]:
        def _op() -> Optional[PatriciaState]:
            with get_db_session() as db:
                row = db.execute(
                    select(PatriciaStateHistoryRecord).order_by(desc(PatriciaStateHistoryRecord.updated_at)).limit(1)
                ).scalar_one_or_none()
                if row is None:
                    return None
                return PatriciaState(
                    state=row.state,
                    current_focus=row.current_focus,
                    active_modules=row.active_modules,
                    last_decision=row.last_decision,
                    updated_at=row.updated_at,
                    confidence=row.confidence,
                )

        return self._with_retry(_op)

    def upsert_strategy_state(self, status: StrategyStatus, source: str = "system") -> None:
        def _op() -> None:
            with get_db_session() as db:
                row = db.execute(
                    select(StrategyStateRecord).where(StrategyStateRecord.strategy_id == status.strategy_id)
                ).scalar_one_or_none()
                if row is None:
                    row = StrategyStateRecord(
                        strategy_id=status.strategy_id,
                        enabled=status.enabled,
                        active=status.active,
                        last_result=status.last_result,
                        trades=status.trades,
                        pnl=status.pnl,
                        success_rate=status.success_rate,
                        updated_by=source,
                        last_updated=status.last_updated,
                    )
                    db.add(row)
                else:
                    row.enabled = status.enabled
                    row.active = status.active
                    row.last_result = status.last_result
                    row.trades = status.trades
                    row.pnl = status.pnl
                    row.success_rate = status.success_rate
                    row.updated_by = source
                    row.last_updated = status.last_updated

                change = StrategyStateChangeRecord(
                    strategy_id=status.strategy_id,
                    enabled=status.enabled,
                    source=source,
                    changed_at=datetime.now(timezone.utc),
                )
                db.add(change)

        self._with_retry(_op)

    def set_strategy_enabled(self, strategy_id: str, enabled: bool, source: str = "api") -> StrategyStatus:
        now = datetime.now(timezone.utc)
        def _op() -> StrategyStatus:
            with get_db_session() as db:
                row = db.execute(
                    select(StrategyStateRecord).where(StrategyStateRecord.strategy_id == strategy_id)
                ).scalar_one_or_none()
                if row is None:
                    row = StrategyStateRecord(
                        strategy_id=strategy_id,
                        enabled=enabled,
                        active=False,
                        last_result=None,
                        trades=0,
                        pnl=0.0,
                        success_rate=0.0,
                        updated_by=source,
                        last_updated=now,
                    )
                    db.add(row)
                else:
                    row.enabled = enabled
                    row.updated_by = source
                    row.last_updated = now

                db.add(
                    StrategyStateChangeRecord(
                        strategy_id=strategy_id,
                        enabled=enabled,
                        source=source,
                        changed_at=now,
                    )
                )
                db.flush()

                return StrategyStatus(
                    strategy_id=row.strategy_id,
                    enabled=row.enabled,
                    active=row.active,
                    last_result=row.last_result,
                    last_updated=row.last_updated,
                    trades=row.trades,
                    pnl=row.pnl,
                    success_rate=row.success_rate,
                )

        return self._with_retry(_op)

    def get_strategies(self) -> list[StrategyStatus]:
        def _op() -> list[StrategyStatus]:
            with get_db_session() as db:
                rows = db.execute(select(StrategyStateRecord).order_by(StrategyStateRecord.strategy_id.asc())).scalars().all()
                return [
                    StrategyStatus(
                        strategy_id=row.strategy_id,
                        enabled=row.enabled,
                        active=row.active,
                        last_result=row.last_result,
                        last_updated=row.last_updated,
                        trades=row.trades,
                        pnl=row.pnl,
                        success_rate=row.success_rate,
                    )
                    for row in rows
                ]

        return self._with_retry(_op)

    def record_lifecycle(self, action: str, running: bool, message: str) -> None:
        def _op() -> None:
            with get_db_session() as db:
                db.add(EngineLifecycleRecord(action=action, running=running, message=message))

        self._with_retry(_op)

    def get_engine_metrics(self) -> EngineMetrics:
        def _op() -> EngineMetrics:
            with get_db_session() as db:
                trade_total = db.execute(select(func.count(TradeLogRecord.id))).scalar_one() or 0
                open_trades = db.execute(
                    select(func.count(LiveTradeRecord.id)).where(LiveTradeRecord.status.in_(["open", "pending"]))
                ).scalar_one() or 0
                realized_pnl = db.execute(select(func.coalesce(func.sum(TradeLogRecord.pnl), 0.0))).scalar_one() or 0.0
                wins = db.execute(
                    select(func.count(TradeLogRecord.id)).where(TradeLogRecord.pnl > 0)
                ).scalar_one() or 0
                avg_latency = db.execute(select(func.avg(TradeLogRecord.latency_ms))).scalar_one()
                win_rate = (wins / trade_total * 100.0) if trade_total else 0.0
                return EngineMetrics(
                    realized_pnl=float(realized_pnl),
                    total_trades=int(trade_total),
                    open_trades=int(open_trades),
                    win_rate=round(win_rate, 2),
                    avg_latency_ms=float(avg_latency) if avg_latency is not None else None,
                )

        return self._with_retry(_op)

    def last_event_id(self) -> int:
        def _op() -> int:
            with get_db_session() as db:
                value = db.execute(select(func.max(EngineEventRecord.id))).scalar_one_or_none()
                return int(value or 0)

        return self._with_retry(_op)

    def seed_strategy_state_if_missing(self, statuses: list[StrategyStatus]) -> None:
        existing = {item.strategy_id for item in self.get_strategies()}
        for status in statuses:
            if status.strategy_id not in existing:
                self.upsert_strategy_state(status, source="seed")

    def _default_risk_policy(self, updated_by: str = "system") -> RiskPolicy:
        return RiskPolicy(
            kill_switch_enabled=False,
            max_open_trades=get_risk_max_open_trades(),
            max_daily_loss=get_risk_max_daily_loss(),
            max_notional_per_trade=get_risk_max_notional_per_trade(),
            max_warnings_before_halt=get_risk_max_warnings_before_halt(),
            updated_at=datetime.now(timezone.utc),
            updated_by=updated_by,
        )

    def get_risk_policy(self) -> RiskPolicy:
        def _op() -> RiskPolicy:
            with get_db_session() as db:
                row = db.execute(select(RiskPolicyRecord).where(RiskPolicyRecord.singleton_key == "default")).scalar_one_or_none()
                if row is None:
                    default = self._default_risk_policy()
                    row = RiskPolicyRecord(
                        singleton_key="default",
                        kill_switch_enabled=default.kill_switch_enabled,
                        max_open_trades=default.max_open_trades,
                        max_daily_loss=default.max_daily_loss,
                        max_notional_per_trade=default.max_notional_per_trade,
                        max_warnings_before_halt=default.max_warnings_before_halt,
                        updated_by=default.updated_by,
                        updated_at=default.updated_at,
                    )
                    db.add(row)
                    db.flush()
                return RiskPolicy(
                    kill_switch_enabled=row.kill_switch_enabled,
                    max_open_trades=row.max_open_trades,
                    max_daily_loss=row.max_daily_loss,
                    max_notional_per_trade=row.max_notional_per_trade,
                    max_warnings_before_halt=row.max_warnings_before_halt,
                    updated_at=row.updated_at,
                    updated_by=row.updated_by,
                )

        return self._with_retry(_op)

    def update_risk_policy(self, patch: RiskPolicyPatch, updated_by: str = "api") -> RiskPolicy:
        def _op() -> RiskPolicy:
            with get_db_session() as db:
                row = db.execute(select(RiskPolicyRecord).where(RiskPolicyRecord.singleton_key == "default")).scalar_one_or_none()
                if row is None:
                    default = self._default_risk_policy(updated_by=updated_by)
                    row = RiskPolicyRecord(
                        singleton_key="default",
                        kill_switch_enabled=default.kill_switch_enabled,
                        max_open_trades=default.max_open_trades,
                        max_daily_loss=default.max_daily_loss,
                        max_notional_per_trade=default.max_notional_per_trade,
                        max_warnings_before_halt=default.max_warnings_before_halt,
                        updated_by=updated_by,
                        updated_at=datetime.now(timezone.utc),
                    )
                    db.add(row)
                    db.flush()

                if patch.max_open_trades is not None:
                    row.max_open_trades = max(1, patch.max_open_trades)
                if patch.max_daily_loss is not None:
                    row.max_daily_loss = max(0.0, patch.max_daily_loss)
                if patch.max_notional_per_trade is not None:
                    row.max_notional_per_trade = max(1.0, patch.max_notional_per_trade)
                if patch.max_warnings_before_halt is not None:
                    row.max_warnings_before_halt = max(1, patch.max_warnings_before_halt)
                row.updated_at = datetime.now(timezone.utc)
                row.updated_by = updated_by

                return RiskPolicy(
                    kill_switch_enabled=row.kill_switch_enabled,
                    max_open_trades=row.max_open_trades,
                    max_daily_loss=row.max_daily_loss,
                    max_notional_per_trade=row.max_notional_per_trade,
                    max_warnings_before_halt=row.max_warnings_before_halt,
                    updated_at=row.updated_at,
                    updated_by=row.updated_by,
                )

        return self._with_retry(_op)

    def set_kill_switch(self, enabled: bool, reason: str, updated_by: str = "api") -> RiskPolicy:
        def _op() -> RiskPolicy:
            with get_db_session() as db:
                row = db.execute(select(RiskPolicyRecord).where(RiskPolicyRecord.singleton_key == "default")).scalar_one_or_none()
                if row is None:
                    default = self._default_risk_policy(updated_by=updated_by)
                    row = RiskPolicyRecord(
                        singleton_key="default",
                        kill_switch_enabled=enabled,
                        max_open_trades=default.max_open_trades,
                        max_daily_loss=default.max_daily_loss,
                        max_notional_per_trade=default.max_notional_per_trade,
                        max_warnings_before_halt=default.max_warnings_before_halt,
                        updated_by=updated_by,
                        updated_at=datetime.now(timezone.utc),
                    )
                    db.add(row)
                else:
                    row.kill_switch_enabled = enabled
                    row.updated_by = updated_by
                    row.updated_at = datetime.now(timezone.utc)

                db.add(
                    RiskIncidentRecord(
                        incident_type="kill_switch_engaged" if enabled else "kill_switch_released",
                        severity="critical" if enabled else "info",
                        message=reason,
                        details={"updated_by": updated_by},
                    )
                )
                db.flush()

                return RiskPolicy(
                    kill_switch_enabled=row.kill_switch_enabled,
                    max_open_trades=row.max_open_trades,
                    max_daily_loss=row.max_daily_loss,
                    max_notional_per_trade=row.max_notional_per_trade,
                    max_warnings_before_halt=row.max_warnings_before_halt,
                    updated_at=row.updated_at,
                    updated_by=row.updated_by,
                )

        return self._with_retry(_op)

    def record_risk_incident(self, incident_type: str, message: str, severity: str = "warning", details: Optional[dict[str, Any]] = None) -> None:
        def _op() -> None:
            with get_db_session() as db:
                db.add(
                    RiskIncidentRecord(
                        incident_type=incident_type,
                        severity=severity,
                        message=message,
                        details=details or {},
                    )
                )

        self._with_retry(_op)

    def record_request_metric(self, route: str, method: str, status_code: int, latency_ms: float) -> None:
        def _op() -> None:
            with get_db_session() as db:
                db.add(
                    RequestMetricRecord(
                        route=route,
                        method=method,
                        status_code=status_code,
                        latency_ms=latency_ms,
                    )
                )

        self._with_retry(_op)

    def get_slo_status(self, window_minutes: int = 60) -> SloStatus:
        now = datetime.now(timezone.utc)
        window_start = now.timestamp() - (window_minutes * 60)

        def _op() -> SloStatus:
            with get_db_session() as db:
                rows = db.execute(
                    select(RequestMetricRecord).where(RequestMetricRecord.created_at >= datetime.fromtimestamp(window_start, tz=timezone.utc))
                ).scalars().all()
                total = len(rows)
                error_count = len([row for row in rows if row.status_code >= 500])
                latencies = sorted([float(row.latency_ms) for row in rows if row.latency_ms >= 0])
                p95 = None
                if latencies:
                    index = int(round((len(latencies) - 1) * 0.95))
                    p95 = latencies[index]
                error_rate = (error_count / total * 100.0) if total else 0.0
                target_error = get_slo_error_budget_percent()
                target_latency = get_slo_p95_latency_ms()
                status = "healthy"
                if error_rate > target_error or (p95 is not None and p95 > target_latency):
                    status = "breached"
                elif error_rate > (target_error * 0.75) or (p95 is not None and p95 > (target_latency * 0.75)):
                    status = "at_risk"
                return SloStatus(
                    target_error_budget_percent=target_error,
                    target_p95_latency_ms=target_latency,
                    measured_error_rate_percent=round(error_rate, 4),
                    measured_p95_latency_ms=round(p95, 3) if p95 is not None else None,
                    status=status,
                    window_minutes=window_minutes,
                    checked_at=now,
                )

        return self._with_retry(_op)

