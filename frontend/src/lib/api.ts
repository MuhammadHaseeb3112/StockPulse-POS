/**
 * The one API client for StockPulse.
 *
 * - Adds `Authorization: Bearer <access>` and `X-Branch-Id` to every request.
 * - On 401 it refreshes the access token once (one shared refresh for parallel requests)
 *   and retries the request. If refresh fails, the session is cleared and `onAuthLost` runs.
 * - Every error becomes an `ApiError` with the backend shape {code, message, fields}.
 */

import { session, type Tokens } from './session'

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? '/api/v1'

export interface FieldErrors {
  [field: string]: string[] | FieldErrors
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly fields: FieldErrors

  constructor(status: number, code: string, message: string, fields: FieldErrors = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
  }
}

type Query = Record<string, string | number | boolean | null | undefined>

export type RequestOptions = {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  query?: Query
  /** Skip the Authorization header (login, refresh). */
  anonymous?: boolean
  /** Send a different branch than the selected one. */
  branchId?: string | number | null
  signal?: AbortSignal
  headers?: Record<string, string>
}

let authLostHandler: (() => void) | null = null

/** Called once when the session can no longer be refreshed (go to login). */
export function onAuthLost(handler: (() => void) | null) {
  authLostHandler = handler
}

function buildUrl(path: string, query?: Query): string {
  const base = API_URL.replace(/\/$/, '')
  const clean = path.startsWith('/') ? path : `/${path}`
  const url = `${base}${clean}`
  if (!query) return url
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') params.append(key, String(value))
  }
  const qs = params.toString()
  return qs ? `${url}?${qs}` : url
}

async function parseError(response: Response): Promise<ApiError> {
  let data: unknown = null
  try {
    data = await response.json()
  } catch {
    /* not JSON */
  }
  if (data && typeof data === 'object' && 'code' in data && 'message' in data) {
    const body = data as { code: string; message: string; fields?: FieldErrors }
    return new ApiError(response.status, body.code, body.message, body.fields ?? {})
  }
  const fallback = response.status >= 500 ? 'Server error. Please try again.' : 'Request failed.'
  return new ApiError(response.status, `http_${response.status}`, fallback)
}

// ---------------------------------------------------------------- token refresh

let refreshPromise: Promise<boolean> | null = null

async function doRefresh(): Promise<boolean> {
  const refresh = session.getRefresh()
  if (!refresh) return false
  try {
    const response = await fetch(buildUrl('/auth/refresh/'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ refresh }),
    })
    if (!response.ok) return false
    const tokens = (await response.json()) as Partial<Tokens>
    if (!tokens.access) return false
    session.setTokens(tokens)
    return true
  } catch {
    return false
  }
}

/** Refresh the access token. Parallel callers share one request. */
export function refreshAccessToken(): Promise<boolean> {
  if (!refreshPromise) {
    refreshPromise = doRefresh().finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}

function authLost() {
  session.clear()
  authLostHandler?.()
}

// ----------------------------------------------------------------------- request

async function send(path: string, options: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json', ...options.headers }
  let body: BodyInit | undefined
  if (options.body instanceof FormData) {
    body = options.body
  } else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.body)
  }
  if (!options.anonymous) {
    const access = session.getAccess()
    if (access) headers.Authorization = `Bearer ${access}`
  }
  const branchId = options.branchId !== undefined ? options.branchId : session.getBranchId()
  if (branchId !== null && branchId !== undefined && branchId !== '') {
    headers['X-Branch-Id'] = String(branchId)
  }
  return fetch(buildUrl(path, options.query), {
    method: options.method ?? 'GET',
    headers,
    body,
    signal: options.signal,
  })
}

export async function request<T = unknown>(path: string, options: RequestOptions = {}): Promise<T> {
  let response: Response
  try {
    response = await send(path, options)
    if (response.status === 401 && !options.anonymous) {
      const refreshed = await refreshAccessToken()
      if (!refreshed) {
        authLost()
        throw await parseError(response)
      }
      response = await send(path, options)
      if (response.status === 401) {
        authLost()
      }
    }
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, 'network_error', 'Cannot reach the server. Check the internet connection.')
  }

  if (!response.ok) throw await parseError(response)
  if (response.status === 204) return undefined as T
  const text = await response.text()
  return (text ? JSON.parse(text) : undefined) as T
}

export const api = {
  get: <T>(path: string, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'GET' }),
  post: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'POST', body }),
  put: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'PUT', body }),
  patch: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'PATCH', body }),
  delete: <T>(path: string, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'DELETE' }),
}

// --------------------------------------------------------------------- auth calls

export type LoginResult = { must_change_password: boolean }

export async function login(username: string, password: string): Promise<LoginResult> {
  const result = await api.post<Tokens & LoginResult>(
    '/auth/login/',
    { username, password },
    { anonymous: true },
  )
  session.setTokens(result)
  return { must_change_password: Boolean(result.must_change_password) }
}

/** Change own password. The server ends other sessions and returns fresh tokens for this one. */
export async function changePassword(oldPassword: string, newPassword: string): Promise<void> {
  const tokens = await api.post<Tokens>('/auth/change-password/', {
    old_password: oldPassword,
    new_password: newPassword,
  })
  session.setTokens(tokens)
}

/** End the session on the server (best effort) and clear it here. */
export async function logout(): Promise<void> {
  const refresh = session.getRefresh()
  if (refresh && session.getAccess()) {
    try {
      await api.post('/auth/logout/', { refresh })
    } catch {
      /* already expired or offline: clearing locally is enough */
    }
  }
  session.clear()
  session.setBranchId(null)
}
