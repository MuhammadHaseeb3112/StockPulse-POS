import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { session } from '@/lib/session'
import type { Me } from '@/lib/types'

export const ME_KEY = ['me'] as const

/**
 * Pick a working branch the user is allowed to use: the saved one if still allowed,
 * else the default branch, else the first. Keeps X-Branch-Id valid.
 */
export function syncBranch(me: Me): number | null {
  const allowed = me.branches.map((b) => b.id)
  const saved = Number(session.getBranchId())
  const chosen =
    saved && allowed.includes(saved)
      ? saved
      : me.default_branch && allowed.includes(me.default_branch)
        ? me.default_branch
        : (allowed[0] ?? null)
  session.setBranchId(chosen)
  return chosen
}

export async function fetchMe(): Promise<Me> {
  // Ask without a branch header: the saved branch may no longer be allowed.
  const me = await api.get<Me>('/auth/me/', { branchId: null })
  syncBranch(me)
  return me
}

export function useMe() {
  return useQuery({ queryKey: ME_KEY, queryFn: fetchMe, staleTime: 5 * 60_000 })
}

/** The logged-in user. Only call inside screens rendered after the Me gate. */
export function useCurrentUser(): Me {
  const { data } = useMe()
  if (!data) throw new Error('useCurrentUser() used outside the logged-in area')
  return data
}
