import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type {
  AdjustmentsReport,
  DailyReport,
  Dashboard,
  ProfitGroup,
  ProfitReport,
  UdhaarReport,
  UdhaarStatus,
  VoidedReport,
} from '@/lib/types'

export type Scope = 'branch' | 'all'
export type Range = { from: string; to: string }

export const reportKeys = {
  all: ['reports'] as const,
  dashboard: (scope: Scope, days: number) => ['reports', 'dashboard', scope, days] as const,
  daily: (scope: Scope, date: string) => ['reports', 'daily', scope, date] as const,
  udhaar: (scope: Scope, status: UdhaarStatus, q: string) => ['reports', 'udhaar', scope, status, q] as const,
  profit: (scope: Scope, range: Range, group: string) => ['reports', 'profit', scope, range, group] as const,
  voided: (scope: Scope, range: Range) => ['reports', 'voided', scope, range] as const,
  adjustments: (scope: Scope, range: Range, reason: string) =>
    ['reports', 'adjustments', scope, range, reason] as const,
}

const branchQuery = (scope: Scope) => (scope === 'all' ? 'all' : undefined)

export function useDashboard(scope: Scope, days: 7 | 30, enabled = true) {
  return useQuery({
    queryKey: reportKeys.dashboard(scope, days),
    queryFn: () => api.get<Dashboard>('/reports/dashboard/', { query: { branch: branchQuery(scope), days } }),
    enabled,
    placeholderData: keepPreviousData,
    refetchInterval: 60_000,
  })
}

export function useDailyReport(scope: Scope, date: string) {
  return useQuery({
    queryKey: reportKeys.daily(scope, date),
    queryFn: () => api.get<DailyReport>('/reports/daily/', { query: { branch: branchQuery(scope), date } }),
    placeholderData: keepPreviousData,
  })
}

export function useUdhaarReport(scope: Scope, status: UdhaarStatus, q: string) {
  return useQuery({
    queryKey: reportKeys.udhaar(scope, status, q),
    queryFn: () =>
      api.get<UdhaarReport>('/reports/udhaar/', {
        query: { branch: branchQuery(scope), status: status || undefined, q: q || undefined },
      }),
    placeholderData: keepPreviousData,
  })
}

export function useProfitReport(scope: Scope, range: Range, group: ProfitGroup | '') {
  return useQuery({
    queryKey: reportKeys.profit(scope, range, group),
    queryFn: () =>
      api.get<ProfitReport>('/reports/profit/', {
        query: { branch: branchQuery(scope), from: range.from, to: range.to, group_by: group || undefined },
      }),
    placeholderData: keepPreviousData,
  })
}

export function useVoidedReport(scope: Scope, range: Range) {
  return useQuery({
    queryKey: reportKeys.voided(scope, range),
    queryFn: () =>
      api.get<VoidedReport>('/reports/voided/', { query: { branch: branchQuery(scope), ...range } }),
    placeholderData: keepPreviousData,
  })
}

export function useAdjustmentsReport(scope: Scope, range: Range, reason: string) {
  return useQuery({
    queryKey: reportKeys.adjustments(scope, range, reason),
    queryFn: () =>
      api.get<AdjustmentsReport>('/reports/adjustments/', {
        query: { branch: branchQuery(scope), ...range, reason: reason || undefined },
      }),
    placeholderData: keepPreviousData,
  })
}
