import ast
import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from api.database import engine
from api.repository import Persistence, init_db
from api.schemas import (
    EngineHealth,
    EngineStatus,
    LiveTrade,
    PatriciaState,
    RiskPolicy,
    RiskPolicyPatch,
    SloStatus,
    StrategyPatch,
    StrategyStatus,
    TradeLog,
    WsEvent,
)
from utils.logger import register_log_subscriber
from utils.performance import get_strategy_metrics
from utils.strategy_state import save_strategy_state


class EngineRuntime:
    def __init__(self) -> None:
        init_db(engine)
        self._lock = threading.Lock()
        self._logger = logging.getLogger("arbitrax.runtime")
        self._store = Persistence()
        now = _utcnow()
        self._running = False
        self._started_at: Optional[datetime] = None
        self._last_heartbeat = now
        self._health = EngineHealth(state="stopped", message="Engine not running", updated_at=now)
        self._patricia_state = PatriciaState(
            state="inactive",
            current_focus="unknown",
            active_modules=[],
            last_decision="No decision yet",
            updated_at=now,
            confidence=0.0,
        )
        self._strategy_status: Dict[str, StrategyStatus] = {}
        self._warnings = 0
        self._risk_policy = self._store.get_risk_policy()

        self._worker_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._engine_core = None
        self._md_collector = None
        self._broker = None
        self._services_bootstrapped = False

        self._user_id, self._wallet_id = self._load_runtime_config()
        self._md_symbols = self._load_md_symbols()
        self._seed_strategy_status()
        if os.getenv("ARBITRAX_SKIP_LOG_INGEST", "0") != "1":
            self._ingest_existing_logs()
        self._sync_strategy_state_file()
        register_log_subscriber(self._on_log_event)

    def _load_runtime_config(self) -> tuple[str, str]:
        cfg_path = os.path.join("config", "strategy_config.json")
        default_user = "demo_user_001"
        default_wallet = "wallet_abc123"
        if not os.path.exists(cfg_path):
            return default_user, default_wallet
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            return cfg.get("user_id", default_user), cfg.get("wallet_id", default_wallet)
        except Exception:
            return default_user, default_wallet

    def _load_md_symbols(self) -> List[str]:
        cfg_path = os.path.join("config", "strategy_config.json")
        default = ["BTC/USD", "ETH/USD", "SOL/USD", "AVAX/USD", "ETC/USD", "BTC/ETH"]
        env = os.getenv("ARBITRAX_MD_SYMBOLS")
        if env:
            return [s.strip() for s in env.split(",") if s.strip()]
        if not os.path.exists(cfg_path):
            return default
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            md = cfg.get("market_data") or {}
            symbols = md.get("symbols") or default
            return symbols if symbols else default
        except Exception:
            return default

    def _bootstrap_services(self) -> None:
        """Load MD bus + FinBERT + Alpaca OMS once; construct long-lived EngineCore."""
        if self._services_bootstrapped:
            return
        from data.collector import bootstrap_market_data
        from ai_layer.finbert_worker import FinBertWorker
        from core.engine_core import EngineCore
        from core.alpaca_broker import AlpacaBroker

        bus, collector = bootstrap_market_data(symbols=self._md_symbols)
        self._md_collector = collector
        FinBertWorker.get().bootstrap()
        broker = AlpacaBroker()
        self._broker = broker
        self._engine_core = EngineCore(
            user_id=self._user_id,
            wallet_id=self._wallet_id,
            bus=bus,
            broker=broker,
        )
        try:
            report = self._engine_core.oms.reconcile()
            self._logger.info("OMS reconcile: %s", report)
        except Exception:
            self._logger.exception("OMS reconcile failed at bootstrap")
        self._engine_core.oms.bind_market_bus(bus)
        self._engine_core.oms.start_bracket_monitor(bus, interval_s=0.5)
        try:
            self._engine_core.start_regime_runtime()
        except Exception:
            self._logger.exception("Failed to start regime trading runtime")
            raise
        self._services_bootstrapped = True
        self._logger.info(
            "Bootstrapped MD bus + FinBERT + Alpaca OMS + RegimeRuntime symbols=%s live_orders=%s",
            self._md_symbols,
            self._engine_core.oms.live_orders,
        )

    def _seed_strategy_status(self) -> None:
        now = _utcnow()
        strategy_ids = self._load_configured_strategies()
        metrics = get_strategy_metrics(self._user_id)
        for strategy_id in strategy_ids:
            data = metrics.get(strategy_id, {})
            trades = int(abs(data.get("pnl", 0.0)) * 100) if strategy_id not in metrics else 0
            if strategy_id in metrics:
                trades = max(1, int((data.get("sharpe", 1.0) - 0.8) * 50))
            success = max(0.0, min(100.0, (data.get("sharpe", 1.0) - 0.8) / 1.6 * 100))
            self._strategy_status[strategy_id] = StrategyStatus(
                strategy_id=strategy_id,
                enabled=True,
                active=False,
                trades=trades,
                pnl=float(data.get("pnl", 0.0)),
                success_rate=round(success, 2),
                last_result=None,
                last_updated=now,
            )
        self._store.seed_strategy_state_if_missing(list(self._strategy_status.values()))
        for strategy in self._store.get_strategies():
            self._strategy_status[strategy.strategy_id] = strategy

    def _load_configured_strategies(self) -> List[str]:
        cfg_path = os.path.join("config", "strategy_config.json")
        default_strategies = [
            "mean_reversion",
            "supertrend",
            "breakout",
            "grid_trading",
        ]
        if not os.path.exists(cfg_path):
            return default_strategies
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            configured = cfg.get("live_allowlist") or cfg.get("active_strategies", [])
            return configured if configured else default_strategies
        except Exception:
            return default_strategies

    def start(self) -> bool:
        started = False
        with self._lock:
            if self._running:
                return False
            self._risk_policy = self._store.get_risk_policy()
            if self._risk_policy.kill_switch_enabled:
                self._store.record_lifecycle("start_blocked", False, "Blocked by kill switch")
                return False
            try:
                self._bootstrap_services()
            except Exception as exc:
                self._logger.exception("Service bootstrap failed")
                self._store.record_lifecycle("start_blocked", False, f"Bootstrap failed: {exc}")
                self._health = EngineHealth(
                    state="degraded",
                    message="Bootstrap failed",
                    last_error=str(exc),
                    updated_at=_utcnow(),
                    warnings=self._warnings,
                )
                return False
            self._running = True
            started = True
            self._stop_event.clear()
            self._started_at = _utcnow()
            self._health = EngineHealth(
                state="healthy",
                message="Engine running",
                updated_at=self._started_at,
                warnings=self._warnings,
            )
            self._store.record_lifecycle("start", True, "Engine start requested")
        if started:
            self._emit_event("engine_status", self.status(), severity="info")

        if os.getenv("ARBITRAX_DISABLE_ENGINE_LOOP", "0") != "1":
            self._worker_thread = threading.Thread(target=self._engine_loop, daemon=True)
            self._worker_thread.start()
        return True

    def stop(self) -> bool:
        stopped = False
        with self._lock:
            if not self._running:
                return False
            self._running = False
            stopped = True
            self._stop_event.set()
            now = _utcnow()
            self._health = EngineHealth(
                state="stopped",
                message="Engine stopped",
                updated_at=now,
                warnings=self._warnings,
            )
            self._last_heartbeat = now
            self._store.record_lifecycle("stop", False, "Engine stop requested")
        if self._md_collector is not None:
            try:
                self._md_collector.stop(timeout=5.0)
            except Exception:
                self._logger.exception("Failed to stop market data collector")
            self._services_bootstrapped = False
            if self._engine_core is not None:
                try:
                    self._engine_core.stop_regime_runtime()
                except Exception:
                    self._logger.exception("Failed to stop regime runtime")
                try:
                    self._engine_core.oms.stop_bracket_monitor()
                except Exception:
                    pass
            self._engine_core = None
        if self._broker is not None:
            try:
                self._broker.close()
            except Exception:
                pass
            self._broker = None
        if stopped:
            self._emit_event("engine_status", self.status(), severity="info")
        return True

    def _engine_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._sync_strategy_state_file()
                if self._engine_core is None:
                    self._bootstrap_services()
                # Bracket pass every cycle (belt-and-suspenders vs monitor thread)
                try:
                    self._engine_core.oms.evaluate_brackets()
                except Exception:
                    self._logger.exception("Bracket evaluation failed")
                self._engine_core.run()
                now = _utcnow()
                with self._lock:
                    self._last_heartbeat = now
                    self._health = EngineHealth(
                        state="healthy",
                        message="Engine cycle completed",
                        updated_at=now,
                        warnings=self._warnings,
                    )
            except Exception as exc:
                self._logger.exception("Engine cycle failed")
                now = _utcnow()
                with self._lock:
                    self._health = EngineHealth(
                        state="degraded",
                        message="Engine cycle failed",
                        last_error=str(exc),
                        warnings=self._warnings,
                        updated_at=now,
                    )
                    self._last_heartbeat = now
                self._emit_event("error", self._health.model_dump(mode="json"), severity="error")

            # Lightweight orchestration interval.
            self._stop_event.wait(10.0)

    def status(self) -> EngineStatus:
        with self._lock:
            now = _utcnow()
            uptime = int((now - self._started_at).total_seconds()) if self._running and self._started_at else 0
            active_ids = sorted(
                [s.strategy_id for s in self._strategy_status.values() if s.enabled and s.active]
            )
            if not active_ids:
                active_ids = [self._patricia_state.current_focus] if self._patricia_state.current_focus != "unknown" else []

            return EngineStatus(
                running=self._running,
                mode="live",
                uptime_seconds=uptime,
                active_strategies=len(active_ids),
                active_strategy_ids=active_ids,
                health=self._health.state,
                last_heartbeat=self._last_heartbeat,
                metrics=self._store.get_engine_metrics(),
                strategy_status=self._store.get_strategies(),
                risk_policy=self._risk_policy,
                diagnostics=self._health,
            )

    def get_live_trades(self) -> List[LiveTrade]:
        return self._store.get_live_trades()

    def get_trade_logs(self) -> List[TradeLog]:
        return self._store.get_trade_logs()

    def get_patricia_state(self) -> PatriciaState:
        persisted = self._store.get_latest_patricia_state()
        if persisted is not None:
            return persisted
        with self._lock:
            return self._patricia_state

    def get_events_since(self, cursor: int) -> tuple[int, List[WsEvent]]:
        if cursor < 0:
            cursor = 0
        rows = self._store.get_events_after(cursor)
        if not rows:
            return self._store.last_event_id(), []
        latest_cursor = rows[-1][0]
        return latest_cursor, [event for _, event in rows]

    def list_strategies(self) -> List[StrategyStatus]:
        return self._store.get_strategies()

    def patch_strategy(self, strategy_id: str, patch: StrategyPatch) -> StrategyStatus:
        status = self._store.set_strategy_enabled(strategy_id, patch.enabled, source="api")
        self._strategy_status[status.strategy_id] = status
        self._sync_strategy_state_file()
        self._emit_event("strategy_update", status, severity="info")
        return status

    def get_risk_policy(self) -> RiskPolicy:
        self._risk_policy = self._store.get_risk_policy()
        return self._risk_policy

    def update_risk_policy(self, patch: RiskPolicyPatch, updated_by: str = "api") -> RiskPolicy:
        policy = self._store.update_risk_policy(patch, updated_by=updated_by)
        self._risk_policy = policy
        self._emit_event("warning", {"event_type": "RISK_POLICY_UPDATED", "policy": policy.model_dump(mode="json")}, severity="warning")
        return policy

    def engage_kill_switch(self, reason: str, updated_by: str = "api") -> RiskPolicy:
        policy = self._store.set_kill_switch(True, reason=reason, updated_by=updated_by)
        self._risk_policy = policy
        if self._engine_core is not None:
            try:
                self._engine_core.oms.set_kill_switch(True)
                flatten_report = self._engine_core.oms.hard_kill_switch_flatten_all()
                self._logger.critical("Kill switch flatten report: %s", flatten_report)
            except Exception:
                self._logger.exception("Kill switch flatten failed")
        self.stop()
        self._emit_event("error", {"event_type": "KILL_SWITCH_ENGAGED", "reason": reason}, severity="error")
        return policy

    def release_kill_switch(self, reason: str, updated_by: str = "api") -> RiskPolicy:
        policy = self._store.set_kill_switch(False, reason=reason, updated_by=updated_by)
        self._risk_policy = policy
        if self._engine_core is not None:
            self._engine_core.oms.set_kill_switch(False)
        self._emit_event("log", {"event_type": "KILL_SWITCH_RELEASED", "reason": reason}, severity="info")
        return policy

    def get_slo_status(self, window_minutes: int = 60) -> SloStatus:
        return self._store.get_slo_status(window_minutes=window_minutes)

    def ingest_event_for_test(self, event_type: str, message: str) -> None:
        self._apply_log({"event_type": event_type, "message": message, "timestamp": _utcnow()}, emit=True)

    def _emit_event(self, event_type: str, payload, severity: str = "info") -> None:
        if hasattr(payload, "model_dump"):
            payload = payload.model_dump(mode="json")
        event = WsEvent(
            sequence=0,
            id=f"evt_{uuid.uuid4().hex}",
            type=event_type,  # type: ignore[arg-type]
            timestamp=_utcnow(),
            payload=payload,
        )
        sequence = self._store.record_event(event, severity=severity)
        event.sequence = sequence

    def _ingest_existing_logs(self) -> None:
        log_path = os.path.join("logs", "arbitrax_engine.log")
        if not os.path.exists(log_path):
            return
        with open(log_path, "r", encoding="utf-8") as log_file:
            for line in log_file:
                parsed = _parse_line(line)
                if not parsed:
                    continue
                self._apply_log(parsed, emit=False)

    def _on_log_event(self, event: Dict[str, str]) -> None:
        parsed = _parse_event_dict(event)
        if not parsed:
            return
        self._apply_log(parsed, emit=True)

    def _apply_log(self, parsed: Dict[str, object], emit: bool) -> None:
        event_type = str(parsed["event_type"])
        message = str(parsed["message"])
        timestamp = parsed["timestamp"]
        now = timestamp if isinstance(timestamp, datetime) else _utcnow()

        with self._lock:
            self._last_heartbeat = now

            if event_type in {"ENGINE_START", "ENGINE_READY"}:
                self._health = EngineHealth(
                    state="healthy",
                    message=message,
                    updated_at=now,
                    warnings=self._warnings,
                )
            elif event_type in {"ENGINE_ERROR", "EXECUTOR_ERROR", "STRATEGY_ERROR"}:
                self._health = EngineHealth(
                    state="degraded",
                    message=event_type,
                    last_error=message,
                    updated_at=now,
                    warnings=self._warnings,
                )
            elif event_type in {"RISK_HALT", "TRADE_BLOCKED", "TRADE_REJECTED", "ROUTER_ERROR"}:
                self._warnings += 1
                self._health = EngineHealth(
                    state="degraded",
                    message=event_type,
                    last_error=message,
                    updated_at=now,
                    warnings=self._warnings,
                )
                if self._warnings >= self._risk_policy.max_warnings_before_halt and not self._risk_policy.kill_switch_enabled:
                    self._store.record_risk_incident(
                        "warning_threshold_breach",
                        f"Warnings reached {self._warnings} (limit {self._risk_policy.max_warnings_before_halt})",
                        severity="critical",
                        details={"warnings": self._warnings},
                    )
                    self._risk_policy = self._store.set_kill_switch(
                        True,
                        reason=f"Automatic halt after {self._warnings} warnings",
                        updated_by="risk-automation",
                    )
                    self._running = False
                    self._stop_event.set()

            if event_type == "PATRICIA_DECISION":
                strategies = _parse_list_like(message)
                if not strategies:
                    parsed = _parse_dict_like(message)
                    if parsed and isinstance(parsed.get("selected"), list):
                        strategies = [str(v) for v in parsed["selected"]]
                focus = strategies[0] if strategies else "unknown"
                self._patricia_state = PatriciaState(
                    state="active" if self._running else "inactive",
                    current_focus=focus,
                    active_modules=strategies,
                    last_decision=f"Selected strategies: {', '.join(strategies)}" if strategies else "No decision yet",
                    updated_at=now,
                    confidence=min(0.95, 0.5 + (0.1 * len(strategies))),
                )
                for sid, status in self._strategy_status.items():
                    status.active = sid in strategies and status.enabled
                    status.last_updated = now
                    self._strategy_status[sid] = status
                    self._store.upsert_strategy_state(status, source="engine")
                self._store.record_patricia_state(self._patricia_state)

            if event_type == "TRADE_EXECUTED":
                payload = _parse_dict_like(message)
                if payload:
                    self._risk_policy = self._store.get_risk_policy()
                    trade = _to_live_trade(payload, now)
                    notional = abs(trade.entry_price * trade.size)
                    if self._risk_policy.kill_switch_enabled:
                        self._store.record_risk_incident(
                            "trade_blocked_kill_switch",
                            f"Blocked trade {trade.id} while kill switch is enabled",
                            severity="critical",
                            details={"trade_id": trade.id},
                        )
                        if emit:
                            self._emit_event(
                                "warning",
                                {"event_type": "TRADE_BLOCKED", "message": "Kill switch enabled", "trade_id": trade.id},
                                severity="warning",
                            )
                        return
                    if notional > self._risk_policy.max_notional_per_trade:
                        self._store.record_risk_incident(
                            "trade_notional_breach",
                            f"Trade {trade.id} notional {notional:.2f} exceeds limit {self._risk_policy.max_notional_per_trade:.2f}",
                            severity="critical",
                            details={"trade_id": trade.id, "notional": notional},
                        )
                        self._risk_policy = self._store.set_kill_switch(
                            True,
                            reason=f"Notional breach on trade {trade.id}",
                            updated_by="risk-automation",
                        )
                        self._running = False
                        self._stop_event.set()
                        if emit:
                            self._emit_event(
                                "error",
                                {
                                    "event_type": "TRADE_REJECTED",
                                    "message": "Notional limit breached and kill switch engaged",
                                    "trade_id": trade.id,
                                },
                                severity="error",
                            )
                        return
                    trade_log = _to_trade_log(payload, now, "executed", event_type)
                    self._store.upsert_live_trade(trade)
                    self._store.insert_trade_log(trade_log)

                    metrics = self._store.get_engine_metrics()
                    if metrics.open_trades > self._risk_policy.max_open_trades or metrics.realized_pnl <= (-1 * self._risk_policy.max_daily_loss):
                        self._store.record_risk_incident(
                            "portfolio_limit_breach",
                            "Risk limits exceeded (open trades or daily loss)",
                            severity="critical",
                            details=metrics.model_dump(mode="json"),
                        )
                        self._risk_policy = self._store.set_kill_switch(
                            True,
                            reason="Portfolio limits exceeded",
                            updated_by="risk-automation",
                        )
                        self._running = False
                        self._stop_event.set()
                        if emit:
                            self._emit_event(
                                "error",
                                {"event_type": "RISK_HALT", "message": "Portfolio risk limits exceeded"},
                                severity="error",
                            )
                        return
                    self._update_strategy_metrics(trade.strategy, trade.side, trade.status, now)
                    if emit:
                        self._emit_event("trade_opened", trade, severity="info")
                        self._emit_event("trade_closed", trade_log, severity="info")

            if event_type in {"TRADE_BLOCKED", "TRADE_REJECTED"}:
                if emit:
                    self._emit_event(
                        "warning",
                        {"event_type": event_type, "message": message, "timestamp": now.isoformat()},
                        severity="warning",
                    )

            if event_type in {"ENGINE_ERROR", "EXECUTOR_ERROR", "STRATEGY_ERROR"} and emit:
                self._emit_event(
                    "error",
                    {"event_type": event_type, "message": message, "timestamp": now.isoformat()},
                    severity="error",
                )

            if event_type == "PATRICIA_DECISION" and emit:
                self._emit_event("patricia_update", self._patricia_state, severity="info")

        if emit:
            self._emit_event("log", {"event_type": event_type, "message": message, "timestamp": now.isoformat()}, severity="info")
            self._emit_event("engine_health", self._health, severity="info")

    def _update_strategy_metrics(self, strategy_id: str, side: str, status: str, now: datetime) -> None:
        strategy = self._strategy_status.get(
            strategy_id,
            StrategyStatus(strategy_id=strategy_id, enabled=True, active=False, last_updated=now),
        )
        strategy.trades += 1
        pnl_delta = 1.0 if side == "buy" and status in {"executed", "closed_profit"} else -1.0
        strategy.pnl += pnl_delta
        if strategy.trades > 0:
            wins = max(0.0, strategy.success_rate / 100.0 * (strategy.trades - 1))
            if pnl_delta > 0:
                wins += 1
            strategy.success_rate = round((wins / strategy.trades) * 100.0, 2)
        strategy.last_result = status
        strategy.last_updated = now
        self._strategy_status[strategy_id] = strategy
        self._store.upsert_strategy_state(strategy, source="engine")

    def _sync_strategy_state_file(self) -> None:
        states = {status.strategy_id: status.enabled for status in self._store.get_strategies()}
        save_strategy_state(states)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_line(line: str) -> Optional[Dict[str, object]]:
    try:
        line = line.strip()
        if not line.startswith("["):
            return None
        timestamp_str, rest = line[1:].split("] [", 1)
        event_type, message = rest.split("] ", 1)
        return {
            "timestamp": _parse_ts(timestamp_str),
            "event_type": event_type,
            "message": message.strip(),
        }
    except Exception:
        return None


def _parse_event_dict(event: Dict[str, str]) -> Optional[Dict[str, object]]:
    try:
        return {
            "timestamp": _parse_ts(event["timestamp"]),
            "event_type": event["event_type"],
            "message": event["message"],
        }
    except Exception:
        return None


def _parse_ts(value: str) -> datetime:
    value = value.replace("Z", "+00:00")
    return datetime.fromisoformat(value)


def _parse_list_like(value: str) -> List[str]:
    try:
        parsed = ast.literal_eval(value)
        if isinstance(parsed, list):
            return [str(v) for v in parsed]
    except Exception:
        pass
    return []


def _parse_dict_like(value: str) -> Optional[Dict[str, object]]:
    try:
        parsed = ast.literal_eval(value)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        return None
    return None


def _to_live_trade(payload: Dict[str, object], timestamp: datetime) -> LiveTrade:
    symbol = str(payload.get("symbol", "unknown"))
    strategy = str(payload.get("strategy", "unknown"))
    side = str(payload.get("side", "buy"))
    trade_id = str(payload.get("id", f"trade_{uuid.uuid4().hex[:10]}"))
    status = str(payload.get("status", "executed"))
    return LiveTrade(
        id=trade_id,
        symbol=symbol,
        strategy=strategy,
        side=side if side in {"buy", "sell", "arbitrage"} else "buy",
        status=status if status in {"open", "pending", "executed", "failed", "closed_profit", "closed_loss"} else "executed",
        entry_price=float(payload.get("price", 0.0)),
        size=float(payload.get("amount", 0.0)),
        exchange=str(payload.get("exchange", "unknown")),
        latency_ms=int(payload["latency_ms"]) if payload.get("latency_ms") is not None else None,
        timestamp=timestamp,
        updated_at=timestamp,
    )


def _to_trade_log(payload: Dict[str, object], timestamp: datetime, result: str, raw_event: str) -> TradeLog:
    side = str(payload.get("side", "buy"))
    entry_price = float(payload.get("price", 0.0))
    size = float(payload.get("amount", 0.0))
    direction = 1.0 if side == "buy" else -1.0
    pnl = direction * float(payload.get("exposure", 0.0))
    return TradeLog(
        id=str(payload.get("id", f"log_{uuid.uuid4().hex[:10]}")),
        symbol=str(payload.get("symbol", "unknown")),
        strategy=str(payload.get("strategy", "unknown")),
        side=side if side in {"buy", "sell", "arbitrage"} else "buy",
        result=result if result in {"open", "pending", "executed", "failed", "closed_profit", "closed_loss"} else "executed",
        pnl=pnl,
        opened_at=timestamp,
        closed_at=timestamp,
        entry_price=entry_price,
        size=size,
        exchange=str(payload.get("exchange", "unknown")) if payload.get("exchange") is not None else None,
        latency_ms=int(payload["latency_ms"]) if payload.get("latency_ms") is not None else None,
        execution_duration_ms=int(payload["execution_duration_ms"]) if payload.get("execution_duration_ms") is not None else None,
        balance_after=float(payload["balance_after"]) if payload.get("balance_after") is not None else None,
        raw_event=raw_event,
    )


runtime = EngineRuntime()
