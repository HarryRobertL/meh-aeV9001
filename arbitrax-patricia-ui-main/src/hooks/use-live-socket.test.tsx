import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { useLiveSocket } from '@/hooks/use-live-socket';

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  url: string;
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  open() {
    this.onopen?.();
  }

  message(payload: unknown) {
    this.onmessage?.({ data: JSON.stringify(payload) } as MessageEvent);
  }

  close() {
    this.onclose?.();
  }
}

function createWrapper(queryClient: QueryClient) {
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  MockWebSocket.instances = [];
});

describe('useLiveSocket', () => {
  it('updates state and cache from websocket events', async () => {
    vi.stubGlobal('WebSocket', MockWebSocket as unknown as typeof WebSocket);
    const queryClient = new QueryClient();
    const { result } = renderHook(() => useLiveSocket(), { wrapper: createWrapper(queryClient) });

    const socket = MockWebSocket.instances[0];
    act(() => {
      socket.open();
      socket.message({
        sequence: 1,
        id: 'evt1',
        type: 'engine_status',
        timestamp: new Date().toISOString(),
        payload: {
          running: true,
          mode: 'live',
          uptime_seconds: 1,
          active_strategies: 0,
          active_strategy_ids: [],
          health: 'healthy',
          last_heartbeat: new Date().toISOString(),
          metrics: { realized_pnl: 0, total_trades: 0, open_trades: 0, win_rate: 0, avg_latency_ms: null },
          strategy_status: [],
          diagnostics: { state: 'healthy', message: 'ok', warnings: 0, updated_at: new Date().toISOString() },
        },
      });
    });

    await waitFor(() => expect(result.current.isConnected).toBe(true));
    const status = queryClient.getQueryData(['engine-status']) as { running: boolean } | undefined;
    expect(status?.running).toBe(true);
  });

  it('attempts reconnect after websocket close', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('WebSocket', MockWebSocket as unknown as typeof WebSocket);
    const queryClient = new QueryClient();
    renderHook(() => useLiveSocket(), { wrapper: createWrapper(queryClient) });

    const firstSocket = MockWebSocket.instances[0];
    act(() => {
      firstSocket.open();
      firstSocket.close();
    });

    act(() => {
      vi.advanceTimersByTime(2500);
    });
    expect(MockWebSocket.instances.length).toBeGreaterThan(1);
    vi.useRealTimers();
  });
});

