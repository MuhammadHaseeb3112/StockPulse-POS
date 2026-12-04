import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type {
  Customer,
  CustomerPayment,
  LedgerEntry,
  Paginated,
  PaymentMethod,
  SaleListRow,
} from '@/lib/types'

export const customerKeys = {
  all: ['customers'] as const,
  list: ['customers', 'list'] as const,
  one: (id: number) => ['customers', 'one', id] as const,
  due: ['customers', 'due'] as const,
}

export function useCustomers(filters: { search?: string; has_balance?: boolean; page?: number }) {
  return useQuery({
    queryKey: [...customerKeys.list, filters],
    queryFn: () =>
      api.get<Paginated<Customer>>('/customers/', {
        query: {
          search: filters.search,
          has_balance: filters.has_balance ? '1' : undefined,
          page: filters.page,
        },
      }),
    placeholderData: keepPreviousData,
  })
}

/** Quick search at the till (name or mobile). */
export function useCustomerSearch(term: string) {
  const q = term.trim()
  return useQuery({
    queryKey: [...customerKeys.list, 'search', q],
    queryFn: () => api.get<Paginated<Customer>>('/customers/', { query: { search: q, page_size: 6 } }),
    enabled: q.length >= 2,
    staleTime: 10_000,
  })
}

export function useCustomer(id: number) {
  return useQuery({ queryKey: customerKeys.one(id), queryFn: () => api.get<Customer>(`/customers/${id}/`) })
}

export type CustomerInput = Pick<Customer, 'name' | 'phone' | 'address' | 'notes'> & {
  credit_limit?: string | null
  is_active?: boolean
}

export function useSaveCustomer(id?: number) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: Partial<CustomerInput>) =>
      id ? api.patch<Customer>(`/customers/${id}/`, body) : api.post<Customer>('/customers/', body),
    onSuccess: () => client.invalidateQueries({ queryKey: customerKeys.all }),
  })
}

export function useLedger(id: number, page: number) {
  return useQuery({
    queryKey: [...customerKeys.one(id), 'ledger', page],
    queryFn: () => api.get<Paginated<LedgerEntry>>(`/customers/${id}/ledger/`, { query: { page } }),
    placeholderData: keepPreviousData,
  })
}

export function useCustomerBills(id: number, open: boolean, page = 1) {
  return useQuery({
    queryKey: [...customerKeys.one(id), 'bills', open, page],
    queryFn: () =>
      api.get<Paginated<SaleListRow>>(`/customers/${id}/bills/`, {
        query: { open: open ? '1' : undefined, page },
      }),
    placeholderData: keepPreviousData,
  })
}

export type ReceiveInput = {
  amount: string
  method: PaymentMethod
  account: number | null
  reference: string
  sale: number | null
  note: string
  slip: File | null
}

export function useReceivePayment(id: number) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (input: ReceiveInput) => {
      const form = new FormData()
      form.set('amount', input.amount)
      form.set('method', input.method)
      if (input.account) form.set('account', String(input.account))
      if (input.reference) form.set('reference', input.reference)
      if (input.sale) form.set('sale', String(input.sale))
      if (input.note) form.set('note', input.note)
      if (input.slip) form.set('slip', input.slip)
      return api.post<CustomerPayment>(`/customers/${id}/payments/`, form)
    },
    onSuccess: () => {
      client.invalidateQueries({ queryKey: customerKeys.all })
      client.invalidateQueries({ queryKey: ['sales'] })
    },
  })
}

export function useDue(days: number) {
  return useQuery({
    queryKey: [...customerKeys.due, days],
    queryFn: () => api.get<Paginated<SaleListRow>>('/customers/due/', { query: { days } }),
  })
}
