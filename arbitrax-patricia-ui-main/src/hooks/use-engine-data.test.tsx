import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { useEngineStatus, useUpdateStrategy } from '@/hooks/use-engine-data';

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('useEngineStatus', () => {
  it('fetches engine status from live endpoint', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          running: true,
          mode: 'live',
          uptime_seconds: 10,
          active_strategies: 1,
          active_strategy_ids: ['arbitrage'],
          health: 'healthy',
          last_heartbeat: new Date().toISOString(),
          metrics: { realized_pnl: 10, total_trades: 2, open_trades: 1, win_rate: 50, avg_latency_ms: null },
          strategy_status: [],
          diagnostics: { state: 'healthy', message: 'ok', warnings: 0, updated_at: new Date().toISOString() },
        }),
        { status: 200 }
      )
    );

    const { result } = renderHook(() => useEngineStatus(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.running).toBe(true);
  });

  it('surfaces error state when API fails', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValue(new Response('forbidden', { status: 401 }));

    const { result } = renderHook(() => useEngineStatus(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe('useUpdateStrategy', () => {
  it('sends patch mutation for strategy toggles', async () => {
    const fetchSpy = vi.spyOn(global, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            strategy_id: 'arbitrage',
            enabled: false,
            active: false,
            trades: 0,
            pnl: 0,
            success_rate: 0,
            last_updated: new Date().toISOString(),
            last_result: null,
          }),
          { status: 200 }
        )
      );

    const { result } = renderHook(() => useUpdateStrategy(), { wrapper: createWrapper() });
    result.current.mutate({ strategyId: 'arbitrage', enabled: false });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/strategies/arbitrage'),
      expect.objectContaining({ method: 'PATCH' })
    );
  });
});

