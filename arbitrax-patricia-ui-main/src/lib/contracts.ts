export type EngineHealthState = 'healthy' | 'degraded' | 'stopped';
export type TradeSide = 'buy' | 'sell' | 'arbitrage';
export type TradeStatus = 'open' | 'pending' | 'executed' | 'failed' | 'closed_profit' | 'closed_loss';

export interface EngineHealth {
  state: EngineHealthState;
  message: string;
  last_error?: string | null;
  warnings: number;
  updated_at: string;
}

export interface StrategyStatus {
  strategy_id: string;
  enabled: boolean;
  active: boolean;
  last_result?: string | null;
  last_updated: string;
  trades: number;
  pnl: number;
  success_rate: number;
}

export interface EngineMetrics {
  realized_pnl: number;
  total_trades: number;
  open_trades: number;
  win_rate: number;
  avg_latency_ms?: number | null;
}

export interface EngineStatus {
  running: boolean;
  mode: 'live' | 'paper';
  uptime_seconds: number;
  active_strategies: number;
  active_strategy_ids: string[];
  health: EngineHealthState;
  last_heartbeat: string;
  metrics: EngineMetrics;
  strategy_status: StrategyStatus[];
  diagnostics: EngineHealth;
}

export interface PatriciaState {
  state: 'active' | 'inactive';
  current_focus: string;
  active_modules: string[];
  last_decision: string;
  updated_at: string;
  confidence: number;
}

export interface LiveTrade {
  id: string;
  symbol: string;
  strategy: string;
  side: TradeSide;
  status: TradeStatus;
  entry_price: number;
  size: number;
  exchange?: string | null;
  latency_ms?: number | null;
  timestamp: string;
  updated_at?: string | null;
}

export interface TradeLog {
  id: string;
  symbol: string;
  strategy: string;
  side: TradeSide;
  result: TradeStatus;
  pnl: number;
  opened_at: string;
  closed_at?: string | null;
  entry_price: number;
  size: number;
  exchange?: string | null;
  latency_ms?: number | null;
  execution_duration_ms?: number | null;
  balance_after?: number | null;
  raw_event?: string | null;
}

export type WsEventType =
  | 'trade_opened'
  | 'trade_updated'
  | 'trade_closed'
  | 'patricia_update'
  | 'strategy_update'
  | 'engine_status'
  | 'engine_health'
  | 'warning'
  | 'error'
  | 'log';

export interface WsEvent<TPayload = unknown> {
  sequence: number;
  id: string;
  type: WsEventType;
  timestamp: string;
  payload: TPayload;
}

export interface StrategyPatch {
  enabled: boolean;
}
