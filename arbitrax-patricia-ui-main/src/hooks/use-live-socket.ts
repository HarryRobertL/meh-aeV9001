import { useEffect, useMemo, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { LIVE_WS_URL } from '@/lib/api';
import { EngineStatus, LiveTrade, PatriciaState, StrategyStatus, TradeLog, WsEvent } from '@/lib/contracts';
import { queryKeys } from '@/hooks/use-engine-data';

type ConnectionState = 'connecting' | 'open' | 'closed' | 'error';

export function useLiveSocket() {
  const queryClient = useQueryClient();
  const [connectionState, setConnectionState] = useState<ConnectionState>('connecting');
  const [lastError, setLastError] = useState<string | null>(null);
  const [events, setEvents] = useState<WsEvent[]>([]);
  const reconnectRef = useRef<number>(0);
  const timeoutRef = useRef<number | null>(null);
  const seenEventIds = useRef<Set<string>>(new Set());
  const lastSequenceRef = useRef<number>(0);

  const maxEvents = 100;

  useEffect(() => {
    let socket: WebSocket | null = null;
    let cancelled = false;

    const connect = () => {
      if (cancelled) return;
      setConnectionState('connecting');
      const separator = LIVE_WS_URL.includes('?') ? '&' : '?';
      socket = new WebSocket(`${LIVE_WS_URL}${separator}cursor=${lastSequenceRef.current}`);

      socket.onopen = () => {
        reconnectRef.current = 0;
        setConnectionState('open');
        setLastError(null);
      };

      socket.onmessage = (message) => {
        try {
          const event = JSON.parse(message.data) as WsEvent;
          if (seenEventIds.current.has(event.id)) return;
          seenEventIds.current.add(event.id);
          lastSequenceRef.current = Math.max(lastSequenceRef.current, event.sequence || 0);

          setEvents((prev) => [event, ...prev].slice(0, maxEvents));
          applyEventToCache(queryClient, event);
        } catch (error) {
          setLastError((error as Error).message);
        }
      };

      socket.onerror = () => {
        setConnectionState('error');
        setLastError('WebSocket error');
      };

      socket.onclose = () => {
        setConnectionState('closed');
        const attempt = reconnectRef.current + 1;
        reconnectRef.current = attempt;
        const delay = Math.min(10000, 1000 * 2 ** Math.min(attempt, 4));
        timeoutRef.current = window.setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (timeoutRef.current !== null) window.clearTimeout(timeoutRef.current);
      if (socket) socket.close();
    };
  }, [queryClient]);

  return useMemo(
    () => ({
      connectionState,
      isConnected: connectionState === 'open',
      lastError,
      events,
    }),
    [connectionState, lastError, events]
  );
}

function applyEventToCache(queryClient: ReturnType<typeof useQueryClient>, event: WsEvent) {
  switch (event.type) {
    case 'trade_opened': {
      const payload = event.payload as LiveTrade;
      queryClient.setQueryData<LiveTrade[]>(queryKeys.liveTrades, (prev = []) => {
        const deduped = prev.filter((t) => t.id !== payload.id);
        return [payload, ...deduped].slice(0, 100);
      });
      break;
    }
    case 'trade_closed': {
      const payload = event.payload as TradeLog;
      queryClient.setQueryData<TradeLog[]>(queryKeys.tradeLogs, (prev = []) => {
        const deduped = prev.filter((t) => t.id !== payload.id);
        return [payload, ...deduped].slice(0, 500);
      });
      break;
    }
    case 'patricia_update': {
      queryClient.setQueryData<PatriciaState>(queryKeys.patriciaState, event.payload as PatriciaState);
      break;
    }
    case 'engine_status': {
      queryClient.setQueryData<EngineStatus>(queryKeys.engineStatus, event.payload as EngineStatus);
      break;
    }
    case 'strategy_update': {
      const payload = event.payload as StrategyStatus;
      queryClient.setQueryData<StrategyStatus[]>(queryKeys.strategies, (prev = []) => {
        const existing = prev.filter((s) => s.strategy_id !== payload.strategy_id);
        return [payload, ...existing].sort((a, b) => a.strategy_id.localeCompare(b.strategy_id));
      });
      break;
    }
    default:
      break;
  }
}
