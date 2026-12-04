import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Branch, Paginated, PaymentAccount, Role, StaffUser, Store } from '@/lib/types'
import { ME_KEY } from '../auth/useMe'

export const keys = {
  store: ['store'] as const,
  branches: ['branches'] as const,
  accounts: ['payment-accounts'] as const,
  staff: ['staff'] as const,
}

// ----------------------------------------------------------------------- store

export function useStore() {
  return useQuery({ queryKey: keys.store, queryFn: () => api.get<Store>('/store/') })
}

export function useUpdateStore() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (data: Partial<Store>) => api.patch<Store>('/store/', data),
    onSuccess: (store) => {
      client.setQueryData(keys.store, store)
      void client.invalidateQueries({ queryKey: ME_KEY })
    },
  })
}

// -------------------------------------------------------------------- branches

export type BranchInput = Pick<Branch, 'name' | 'code' | 'phone' | 'address' | 'is_active'>

export function useBranches() {
  return useQuery({ queryKey: keys.branches, queryFn: () => api.get<Branch[]>('/branches/') })
}

export function useSaveBranch() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...data }: Partial<BranchInput> & { id?: number }) =>
      id ? api.patch<Branch>(`/branches/${id}/`, data) : api.post<Branch>('/branches/', data),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: keys.branches })
      void client.invalidateQueries({ queryKey: ME_KEY })
    },
  })
}

// ------------------------------------------------------------ payment accounts

export type AccountInput = Pick<PaymentAccount, 'name' | 'account_type' | 'account_number' | 'is_active'>

export function usePaymentAccounts() {
  return useQuery({ queryKey: keys.accounts, queryFn: () => api.get<PaymentAccount[]>('/payment-accounts/') })
}

export function useSaveAccount() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...data }: Partial<AccountInput> & { id?: number }) =>
      id
        ? api.patch<PaymentAccount>(`/payment-accounts/${id}/`, data)
        : api.post<PaymentAccount>('/payment-accounts/', data),
    onSuccess: () => void client.invalidateQueries({ queryKey: keys.accounts }),
  })
}

// ----------------------------------------------------------------------- staff

export type StaffInput = {
  username?: string
  first_name?: string
  last_name?: string
  phone?: string
  role?: Exclude<Role, 'owner'>
  branches?: number[]
  default_branch?: number | null
  is_active?: boolean
}

export function useStaff(filters: { role?: string; search?: string }) {
  return useQuery({
    queryKey: [...keys.staff, filters],
    queryFn: () =>
      api.get<Paginated<StaffUser>>('/auth/users/', {
        query: { role: filters.role, search: filters.search, page_size: 200 },
      }),
  })
}

export function useCreateStaff() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (data: StaffInput) =>
      api.post<{ user: StaffUser; temporary_password: string }>('/auth/users/', data),
    onSuccess: () => void client.invalidateQueries({ queryKey: keys.staff }),
  })
}

export function useUpdateStaff() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...data }: StaffInput & { id: number }) =>
      api.patch<StaffUser>(`/auth/users/${id}/`, data),
    onSuccess: () => void client.invalidateQueries({ queryKey: keys.staff }),
  })
}

export function useResetPassword() {
  return useMutation({
    mutationFn: (id: number) => api.post<{ temporary_password: string }>(`/auth/users/${id}/reset-password/`),
  })
}
