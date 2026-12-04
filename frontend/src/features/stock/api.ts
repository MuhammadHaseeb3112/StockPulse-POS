import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { AdjustReason, Movement, MovementType, Paginated, StockRow } from '@/lib/types'

export const stockKeys = {
  list: ['stock', 'list'] as const,
  movements: ['stock', 'movements'] as const,
}

export function useStock(filters: { q?: string; low?: boolean; product?: string; page?: number }) {
  return useQuery({
    queryKey: [...stockKeys.list, filters],
    queryFn: () =>
      api.get<Paginated<StockRow>>('/inventory/stock/', {
        query: {
          q: filters.q,
          low: filters.low ? 'true' : undefined,
          product: filters.product,
          page: filters.page,
        },
      }),
    placeholderData: keepPreviousData,
  })
}

/** Variant search for stock forms (active items, with stock in the current branch). */
export function useStockSearch(term: string) {
  const q = term.trim()
  return useQuery({
    queryKey: [...stockKeys.list, 'search', q],
    queryFn: () => api.get<Paginated<StockRow>>('/inventory/stock/', { query: { q, page_size: 10 } }),
    enabled: q.length >= 2,
    staleTime: 5_000,
  })
}

export function useMovements(filters: {
  movement_type?: MovementType | ''
  variant?: number
  page?: number
}) {
  return useQuery({
    queryKey: [...stockKeys.movements, filters],
    queryFn: () =>
      api.get<Paginated<Movement>>('/inventory/movements/', {
        query: { movement_type: filters.movement_type, variant: filters.variant, page: filters.page },
      }),
    placeholderData: keepPreviousData,
  })
}

function useStockMutation<TVars, TResult>(fn: (vars: TVars) => Promise<TResult>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['stock'] })
      void client.invalidateQueries({ queryKey: ['catalog', 'products'] })
      void client.invalidateQueries({ queryKey: ['catalog', 'product'] })
    },
  })
}

export type StockLine = { variant: number; quantity: string }

export const useReceive = () =>
  useStockMutation((data: { lines: StockLine[]; reference?: string; note?: string }) =>
    api.post<{ movements: number }>('/inventory/stock/receive/', data),
  )

export const useAdjust = () =>
  useStockMutation(
    (data: {
      variant: number
      reason: AdjustReason
      quantity_change?: string
      counted?: string
      note?: string
    }) => api.post<Movement>('/inventory/stock/adjust/', data),
  )

export const useTransfer = () =>
  useStockMutation((data: { to_branch: number; lines: StockLine[]; note?: string }) =>
    api.post<{ reference: string }>('/inventory/stock/transfer/', data),
  )
