from datetime import datetime
from typing import List, Literal, Optional, Union

from pydantic import BaseModel, Field


EngineHealthState = Literal["healthy", "degraded", "stopped"]
EngineMode = Literal["live", "paper"]
TradeSide = Literal["buy", "sell", "arbitrage"]
TradeStatus = Literal["open", "pending", "executed", "failed", "closed_profit", "closed_loss"]
WsEventType = Literal[
    "trade_opened",
    "trade_updated",
    "trade_closed",
    "patricia_update",
    "strategy_update",
    "engine_status",
    "engine_health",
    "warning",
    "error",
    "log",
]


class EngineHealth(BaseModel):
    state: EngineHealthState = "stopped"
    message: str = "Engine not running"
    last_error: Optional[str] = None
    warnings: int = 0
    updated_at: datetime


class EngineMetrics(BaseModel):
    realized_pnl: float = 0.0
    total_trades: int = 0
    open_trades: int = 0
    win_rate: float = 0.0
    avg_latency_ms: Optional[float] = None


class RiskPolicy(BaseModel):
    kill_switch_enabled: bool = False
    max_open_trades: int = 50
    max_daily_loss: float = 5000.0
    max_notional_per_trade: float = 100000.0
    max_warnings_before_halt: int = 10
    updated_at: datetime
    updated_by: str = "system"


class RiskPolicyPatch(BaseModel):
    max_open_trades: Optional[int] = None
    max_daily_loss: Optional[float] = None
    max_notional_per_trade: Optional[float] = None
    max_warnings_before_halt: Optional[int] = None


class SloStatus(BaseModel):
    target_error_budget_percent: float = 0.1
    target_p95_latency_ms: int = 500
    measured_error_rate_percent: float = 0.0
    measured_p95_latency_ms: Optional[float] = None
    status: Literal["healthy", "at_risk", "breached"] = "healthy"
    window_minutes: int = 60
    checked_at: datetime


class StrategyStatus(BaseModel):
    strategy_id: str
    enabled: bool = False
    active: bool = False
    last_result: Optional[str] = None
    last_updated: datetime
    trades: int = 0
    pnl: float = 0.0
    success_rate: float = 0.0


class PatriciaState(BaseModel):
    state: Literal["active", "inactive"] = "inactive"
    current_focus: str = "unknown"
    active_modules: List[str] = Field(default_factory=list)
    last_decision: str = "No decision yet"
    updated_at: datetime
    confidence: float = 0.0


class EngineStatus(BaseModel):
    running: bool
    mode: EngineMode = "live"
    uptime_seconds: int = 0
    active_strategies: int = 0
    active_strategy_ids: List[str] = Field(default_factory=list)
    health: EngineHealthState = "stopped"
    last_heartbeat: datetime
    metrics: EngineMetrics = Field(default_factory=EngineMetrics)
    strategy_status: List[StrategyStatus] = Field(default_factory=list)
    risk_policy: RiskPolicy
    diagnostics: EngineHealth


class LiveTrade(BaseModel):
    id: str
    symbol: str
    strategy: str
    side: TradeSide = "buy"
    status: TradeStatus = "open"
    entry_price: float = 0.0
    size: float = 0.0
    exchange: Optional[str] = None
    latency_ms: Optional[int] = None
    timestamp: datetime
    updated_at: Optional[datetime] = None


class TradeLog(BaseModel):
    id: str
    symbol: str
    strategy: str
    side: TradeSide = "buy"
    result: TradeStatus = "executed"
    pnl: float = 0.0
    opened_at: datetime
    closed_at: Optional[datetime] = None
    entry_price: float = 0.0
    size: float = 0.0
    exchange: Optional[str] = None
    latency_ms: Optional[int] = None
    execution_duration_ms: Optional[int] = None
    balance_after: Optional[float] = None
    raw_event: Optional[str] = None


class WsEvent(BaseModel):
    sequence: int = 0
    id: str
    type: WsEventType
    timestamp: datetime
    payload: Union[LiveTrade, TradeLog, PatriciaState, StrategyStatus, EngineStatus, EngineHealth, dict]


class StrategyPatch(BaseModel):
    enabled: bool
