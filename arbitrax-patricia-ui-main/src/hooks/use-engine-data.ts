import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';

export const queryKeys = {
  engineStatus: ['engine-status'] as const,
  liveTrades: ['live-trades'] as const,
  tradeLogs: ['trade-logs'] as const,
  patriciaState: ['patricia-state'] as const,
  strategies: ['strategies'] as const,
};

export function useEngineStatus() {
  return useQuery({
    queryKey: queryKeys.engineStatus,
    queryFn: api.getEngineStatus,
    refetchInterval: 10000,
  });
}

export function useLiveTrades() {
  return useQuery({
    queryKey: queryKeys.liveTrades,
    queryFn: api.getLiveTrades,
    refetchInterval: 10000,
  });
}

export function useTradeLogs() {
  return useQuery({
    queryKey: queryKeys.tradeLogs,
    queryFn: api.getTradeLogs,
    refetchInterval: 20000,
  });
}

export function usePatriciaState() {
  return useQuery({
    queryKey: queryKeys.patriciaState,
    queryFn: api.getPatriciaState,
    refetchInterval: 10000,
  });
}

export function useStrategies() {
  return useQuery({
    queryKey: queryKeys.strategies,
    queryFn: api.getStrategies,
    refetchInterval: 10000,
  });
}

export function useUpdateStrategy() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ strategyId, enabled }: { strategyId: string; enabled: boolean }) =>
      api.patchStrategy(strategyId, { enabled }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.strategies });
      queryClient.invalidateQueries({ queryKey: queryKeys.engineStatus });
    },
  });
}
