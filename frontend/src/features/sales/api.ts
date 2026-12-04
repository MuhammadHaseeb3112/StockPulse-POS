import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Paginated, PaymentMethod, Quote, Sale, SaleListRow, StockRow } from '@/lib/types'

export const salesKeys = {
  all: ['sales'] as const,
  list: ['sales', 'list'] as const,
  one: (id: number | string) => ['sales', 'one', String(id)] as const,
  held: ['sales', 'held'] as const,
}

/** One cart line as the till keeps it. `row` is what the scanner/search found. */
export type CartLine = {
  key: string
  variant: number
  name: string
  detail: string
  unit: string
  allowDecimal: boolean
  price: string
  stock: string
  quantity: string
  discount: string
}

export type CartPayment = {
  key: string
  method: PaymentMethod
  account: number | null
  amount: string
  reference: string
  voucherCode?: string
}

export type SaleInput = {
  uuid: string
  items: Array<{ variant: number; quantity: string; manual_discount: string }>
  bill_discount: string
  payments: Array<{
    method: PaymentMethod
    account: number | null
    amount: string
    reference: string
    voucher_code?: string
  }>
  change_confirmed: boolean
  customer: number | null
  customer_name: string
  customer_phone: string
  due_date: string | null
  note: string
}

export function cartItems(lines: CartLine[]) {
  return lines.map((l) => ({
    variant: l.variant,
    quantity: l.quantity || '0',
    manual_discount: l.discount || '0',
  }))
}

/** Server totals for the cart (debounced by the caller through `key`). */
export function useQuote(lines: CartLine[], billDiscount: string) {
  const items = cartItems(lines).filter((i) => Number(i.quantity) > 0)
  return useQuery({
    queryKey: [...salesKeys.all, 'quote', items, billDiscount],
    queryFn: () => api.post<Quote>('/sales/quote/', { items, bill_discount: billDiscount || '0' }),
    enabled: items.length > 0,
    placeholderData: keepPreviousData,
    retry: false,
    staleTime: 30_000,
  })
}

export function useCreateSale() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: SaleInput) => api.post<Sale>('/sales/', body),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: salesKeys.list })
      client.invalidateQueries({ queryKey: ['stock'] })
      client.invalidateQueries({ queryKey: ['customers'] })
    },
  })
}

export type SaleFilters = {
  date?: string
  status?: string
  payment_status?: string
  q?: string
  page?: number
}

export function useSales(filters: SaleFilters) {
  return useQuery({
    queryKey: [...salesKeys.list, filters],
    queryFn: () => api.get<Paginated<SaleListRow>>('/sales/', { query: { ...filters } }),
    placeholderData: keepPreviousData,
  })
}

export function useSale(id: number | string | undefined) {
  return useQuery({
    queryKey: salesKeys.one(id ?? ''),
    queryFn: () => api.get<Sale>(`/sales/${id}/`),
    enabled: id !== undefined && id !== '',
  })
}

export function useVoidSale(id: number) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (reason: string) => api.post<Sale>(`/sales/${id}/void/`, { reason }),
    onSuccess: (sale) => {
      client.setQueryData(salesKeys.one(id), sale)
      client.invalidateQueries({ queryKey: salesKeys.list })
      client.invalidateQueries({ queryKey: ['stock'] })
      client.invalidateQueries({ queryKey: ['customers'] })
    },
  })
}

// ------------------------------------------------------------------ held bills

export type HeldCart = {
  lines: CartLine[]
  billDiscount: string
  customerName: string
  customerPhone: string
}
export type HeldSale = { id: number; label: string; cart: HeldCart; cashier_name: string; created_at: string }

export function useHeld() {
  return useQuery({ queryKey: salesKeys.held, queryFn: () => api.get<HeldSale[]>('/sales/held/') })
}

export function useHold() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { label: string; cart: HeldCart }) => api.post<HeldSale>('/sales/held/', body),
    onSuccess: () => client.invalidateQueries({ queryKey: salesKeys.held }),
  })
}

export function useDropHeld() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api.delete(`/sales/held/${id}/`),
    onSuccess: () => client.invalidateQueries({ queryKey: salesKeys.held }),
  })
}

// ------------------------------------------------------------------ finding items

export function searchItems(q: string) {
  return api.get<Paginated<StockRow>>('/inventory/stock/', { query: { q, page_size: 8 } })
}
