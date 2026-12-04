import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { SaleInput } from '@/features/sales/api'
import { api } from '@/lib/api'
import type {
  ItemCondition,
  Paginated,
  RefundMethod,
  ReturnPreview,
  Sale,
  SaleReturn,
  Voucher,
} from '@/lib/types'

export type ReturnLineInput = { sale_item: number; quantity: string; condition: ItemCondition }

export type ReturnInput = {
  sale: number
  items: ReturnLineInput[]
  refund_method: RefundMethod | ''
  refund_account: number | null
  reason: string
}

export const returnKeys = { all: ['returns'] as const }

function invalidate(client: ReturnType<typeof useQueryClient>) {
  for (const key of [['returns'], ['sales'], ['stock'], ['customers']])
    client.invalidateQueries({ queryKey: key })
}

export function findBill(number: string) {
  return api.get<Sale>(`/sales/by-number/${encodeURIComponent(number.trim())}/`)
}

export function useReturnPreview(sale: number | undefined, items: ReturnLineInput[]) {
  return useQuery({
    // Own key: saving a return refreshes ['returns'] and must not re-send the old preview.
    queryKey: ['return-preview', sale, items],
    queryFn: () => api.post<ReturnPreview>('/returns/preview/', { sale, items }),
    enabled: !!sale && items.length > 0,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useCreateReturn() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: ReturnInput) => api.post<SaleReturn>('/returns/', body),
    onSuccess: () => invalidate(client),
  })
}

export function useExchange() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (
      body: ReturnInput & {
        new_sale: Omit<SaleInput, 'customer' | 'customer_name' | 'customer_phone' | 'due_date'>
      },
    ) => api.post<{ return: SaleReturn; sale: Sale }>('/returns/exchange/', body),
    onSuccess: () => invalidate(client),
  })
}

export function useReturns(page: number) {
  return useQuery({
    queryKey: [...returnKeys.all, 'list', page],
    queryFn: () => api.get<Paginated<SaleReturn>>('/returns/', { query: { page } }),
    placeholderData: keepPreviousData,
  })
}

export function useReturn(id: number | null) {
  return useQuery({
    queryKey: [...returnKeys.all, 'one', id],
    queryFn: () => api.get<SaleReturn>(`/returns/${id}/`),
    enabled: id !== null,
  })
}

export function getVoucher(code: string) {
  return api.get<Voucher>(`/returns/vouchers/${encodeURIComponent(code.trim())}/`)
}
