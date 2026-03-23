import { EngineStatus, LiveTrade, PatriciaState, StrategyPatch, StrategyStatus, TradeLog } from '@/lib/contracts';

export const API_BASE_URL = import.meta.env.VITE_ARBITRAX_API_BASE_URL ?? 'http://localhost:8000';
const API_TOKEN = import.meta.env.VITE_ARBITRAX_API_TOKEN ?? '';
const WS_BASE_URL = API_BASE_URL.startsWith('https://')
  ? API_BASE_URL.replace('https://', 'wss://')
  : API_BASE_URL.replace('http://', 'ws://');

export const LIVE_WS_URL = `${WS_BASE_URL}/ws/live${API_TOKEN ? `?token=${encodeURIComponent(API_TOKEN)}` : ''}`;

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(API_TOKEN ? { Authorization: `Bearer ${API_TOKEN}` } : {}),
    },
    ...options,
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(`API ${response.status}: ${text || response.statusText}`);
  }

  return response.json() as Promise<T>;
}

export const api = {
  getEngineStatus: () => request<EngineStatus>('/engine/status'),
  getLiveTrades: () => request<LiveTrade[]>('/trades/live'),
  getTradeLogs: () => request<TradeLog[]>('/trades/logs'),
  getPatriciaState: () => request<PatriciaState>('/patricia/state'),
  getStrategies: () => request<StrategyStatus[]>('/strategies'),
  patchStrategy: (strategyId: string, patch: StrategyPatch) =>
    request<StrategyStatus>(`/strategies/${strategyId}`, { method: 'PATCH', body: JSON.stringify(patch) }),
  startEngine: () => request<{ started: boolean; running: boolean }>('/engine/start', { method: 'POST' }),
  stopEngine: () => request<{ stopped: boolean; running: boolean }>('/engine/stop', { method: 'POST' }),
};
