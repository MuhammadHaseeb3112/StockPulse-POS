/**
 * Tokens and the selected branch, kept in localStorage so a page reload keeps the user logged in.
 * Every access is wrapped: storage can be blocked (private mode) or full.
 */

const ACCESS_KEY = 'sp.access'
const REFRESH_KEY = 'sp.refresh'
const BRANCH_KEY = 'sp.branch'

/** Fallback copy when localStorage is not available. */
const memory = new Map<string, string>()

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return memory.get(key) ?? null
  }
}

function write(key: string, value: string | null) {
  if (value === null) memory.delete(key)
  else memory.set(key, value)
  try {
    if (value === null) window.localStorage.removeItem(key)
    else window.localStorage.setItem(key, value)
  } catch {
    /* storage blocked: memory copy is used */
  }
}

export type Tokens = { access: string; refresh: string }

export const session = {
  getAccess: () => read(ACCESS_KEY),
  getRefresh: () => read(REFRESH_KEY),
  setTokens(tokens: Partial<Tokens>) {
    if (tokens.access !== undefined) write(ACCESS_KEY, tokens.access)
    if (tokens.refresh !== undefined) write(REFRESH_KEY, tokens.refresh)
  },
  clear() {
    write(ACCESS_KEY, null)
    write(REFRESH_KEY, null)
  },
  isLoggedIn: () => Boolean(read(REFRESH_KEY)),

  /** Working branch id, sent as the X-Branch-Id header. */
  getBranchId: () => read(BRANCH_KEY),
  setBranchId(id: string | number | null) {
    write(BRANCH_KEY, id === null ? null : String(id))
  },
}
