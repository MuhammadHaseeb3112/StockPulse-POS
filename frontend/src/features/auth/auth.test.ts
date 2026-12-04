import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mobileNavItems, visibleNavItems } from '@/components/layout/nav'
import { changePassword, login, logout } from '@/lib/api'
import { session } from '@/lib/session'
import { roleAtLeast, type Me } from '@/lib/types'
import { passwordProblems } from './password'
import { syncBranch } from './useMe'

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

const baseMe = {
  default_branch: 2,
  branches: [
    { id: 1, name: 'Main', code: 'MAIN' },
    { id: 2, name: 'Bazar', code: 'BAZAR' },
  ],
} as unknown as Me

describe('roles and menu', () => {
  it('follows the ladder', () => {
    expect(roleAtLeast('owner', 'manager')).toBe(true)
    expect(roleAtLeast('manager', 'owner')).toBe(false)
    expect(roleAtLeast('cashier', 'cashier')).toBe(true)
    expect(roleAtLeast(undefined, 'cashier')).toBe(false)
  })

  it('hides manager screens from cashiers', () => {
    const cashier = visibleNavItems('cashier').map((i) => i.to)
    expect(cashier).toContain('/pos')
    expect(cashier).not.toContain('/settings')
    expect(cashier).not.toContain('/products')
    expect(visibleNavItems('manager').map((i) => i.to)).toContain('/settings')
  })

  it('bottom bar shows at most 4 items, the rest go to More', () => {
    const { main, rest } = mobileNavItems('owner')
    expect(main.length).toBeLessThanOrEqual(4)
    expect(rest.some((i) => i.to === '/settings')).toBe(true)
  })
})

describe('syncBranch', () => {
  it('keeps a saved branch that is still allowed', () => {
    session.setBranchId(1)
    expect(syncBranch(baseMe)).toBe(1)
  })

  it('falls back to the default branch when the saved one is not allowed', () => {
    session.setBranchId(99)
    expect(syncBranch(baseMe)).toBe(2)
    expect(session.getBranchId()).toBe('2')
  })

  it('uses the first branch when there is no default', () => {
    expect(syncBranch({ ...baseMe, default_branch: null })).toBe(1)
  })

  it('clears the branch when the user has none', () => {
    session.setBranchId(5)
    expect(syncBranch({ ...baseMe, branches: [], default_branch: null })).toBeNull()
    expect(session.getBranchId()).toBeNull()
  })
})

describe('passwordProblems', () => {
  it('flags short and number-only passwords', () => {
    expect(passwordProblems('abc')).toContain('At least 8 characters')
    expect(passwordProblems('12345678')).toContain('Not only numbers')
    expect(passwordProblems('kapra-123')).toEqual([])
  })
})

describe('auth calls', () => {
  let fetchMock: ReturnType<typeof vi.fn<(url: string, init: RequestInit) => Promise<Response>>>
  beforeEach(() => {
    fetchMock = vi.fn<(url: string, init: RequestInit) => Promise<Response>>()
    vi.stubGlobal('fetch', fetchMock)
  })
  afterEach(() => vi.unstubAllGlobals())

  it('login reports must_change_password', async () => {
    fetchMock.mockResolvedValueOnce(json(200, { access: 'A', refresh: 'R', must_change_password: true }))
    await expect(login('ali', 'temp-2345-pass')).resolves.toEqual({ must_change_password: true })
  })

  it('changePassword stores the new tokens', async () => {
    session.setTokens({ access: 'OLD', refresh: 'OLDR' })
    fetchMock.mockResolvedValueOnce(json(200, { access: 'NEW', refresh: 'NEWR' }))
    await changePassword('old', 'new-pass-123')
    const body = JSON.parse(String(fetchMock.mock.calls[0][1].body))
    expect(body).toEqual({ old_password: 'old', new_password: 'new-pass-123' })
    expect(session.getAccess()).toBe('NEW')
    expect(session.getRefresh()).toBe('NEWR')
  })

  it('logout tells the server and clears the session even if the call fails', async () => {
    session.setTokens({ access: 'A', refresh: 'R' })
    session.setBranchId(3)
    fetchMock.mockRejectedValueOnce(new TypeError('offline'))
    await logout()
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/auth/logout/')
    expect(session.isLoggedIn()).toBe(false)
    expect(session.getBranchId()).toBeNull()
  })
})
