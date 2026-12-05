import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Paginated, PromoPriceRow, PromoStatus, PromoType, Promotion } from '@/lib/types'

export const promoKeys = {
  all: ['promotions'] as const,
  list: (status: PromoStatus | '', q: string, page: number) =>
    ['promotions', 'list', status, q, page] as const,
  items: (id: number) => ['promotions', 'items', id] as const,
}

export type TargetInput = {
  category?: number | null
  brand?: number | null
  product?: number | null
  variant?: number | null
  size?: string
  color?: string
}

export type PromotionInput = {
  name: string
  promo_type: PromoType
  value: string
  starts_at: string
  ends_at: string
  all_branches: boolean
  branches: number[]
  is_active: boolean
  targets: TargetInput[]
}

export function usePromotions(status: PromoStatus | '', q: string, page: number) {
  return useQuery({
    queryKey: promoKeys.list(status, q, page),
    queryFn: () =>
      api.get<Paginated<Promotion>>('/promotions/', {
        query: { status: status || undefined, q: q || undefined, page },
      }),
    placeholderData: keepPreviousData,
  })
}

export function useSavePromotion() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...data }: Partial<PromotionInput> & { id?: number }) =>
      id ? api.patch<Promotion>(`/promotions/${id}/`, data) : api.post<Promotion>('/promotions/', data),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: promoKeys.all })
      // Prices at the till change with promotions.
      void client.invalidateQueries({ queryKey: ['sales', 'quote'] })
    },
  })
}

export function usePromotionItems(id: number | null) {
  return useQuery({
    queryKey: promoKeys.items(id ?? 0),
    queryFn: () => api.get<{ count: number; items: PromoPriceRow[] }>(`/promotions/${id}/items/`),
    enabled: id !== null,
  })
}
