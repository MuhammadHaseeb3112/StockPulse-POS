import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Dashboard } from '@/lib/types'

export const reportKeys = {
  all: ['reports'] as const,
  dashboard: (scope: 'branch' | 'all', days: number) => ['reports', 'dashboard', scope, days] as const,
}

export function useDashboard(scope: 'branch' | 'all', days: 7 | 30, enabled = true) {
  return useQuery({
    queryKey: reportKeys.dashboard(scope, days),
    queryFn: () =>
      api.get<Dashboard>('/reports/dashboard/', {
        query: { branch: scope === 'all' ? 'all' : undefined, days },
      }),
    enabled,
    placeholderData: keepPreviousData,
    refetchInterval: 60_000,
  })
}
