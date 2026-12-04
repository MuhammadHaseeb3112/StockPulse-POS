import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api, login, onAuthLost } from './api'
import { session } from './session'

type Call = { url: string; init: RequestInit }

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

function header(init: RequestInit, name: string): string | undefined {
  return (init.headers as Record<string, string> | undefined)?.[name]
}

let calls: Call[]
let fetchMock: ReturnType<typeof vi.fn<(url: string, init: RequestInit) => Promise<Response>>>

beforeEach(() => {
  calls = []
  fetchMock = vi.fn<(url: string, init: RequestInit) => Promise<Response>>()
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
    calls.push({ url, init })
    return fetchMock(url, init)
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  onAuthLost(null)
})

describe('api client', () => {
  it('sends the JWT and X-Branch-Id headers', async () => {
    session.setTokens({ access: 'A1', refresh: 'R1' })
    session.setBranchId(7)
    fetchMock.mockResolvedValueOnce(json(200, { ok: true }))

    const data = await api.get<{ ok: boolean }>('/products/', {
      query: { search: 'lawn', page: 2, empty: '' },
    })

    expect(data).toEqual({ ok: true })
    expect(calls[0].url).toBe('/api/v1/products/?search=lawn&page=2')
    expect(header(calls[0].init, 'Authorization')).toBe('Bearer A1')
    expect(header(calls[0].init, 'X-Branch-Id')).toBe('7')
  })

  it('sends a JSON body', async () => {
    session.setTokens({ access: 'A1', refresh: 'R1' })
    fetchMock.mockResolvedValueOnce(json(201, { id: 1 }))
    await api.post('/sales/', { total: '3700.00' })
    expect(calls[0].init.method).toBe('POST')
    expect(calls[0].init.body).toBe('{"total":"3700.00"}')
    expect(header(calls[0].init, 'Content-Type')).toBe('application/json')
  })

  it('refreshes once on 401 and retries with the new token', async () => {
    session.setTokens({ access: 'OLD', refresh: 'R1' })
    fetchMock
      .mockResolvedValueOnce(json(401, { code: 'token_not_valid', message: 'Expired', fields: {} }))
      .mockResolvedValueOnce(json(200, { access: 'NEW', refresh: 'R2' }))
      .mockResolvedValueOnce(json(200, { done: true }))

    const data = await api.get('/me/')

    expect(data).toEqual({ done: true })
    expect(calls[1].url).toBe('/api/v1/auth/refresh/')
    expect(calls[1].init.body).toBe('{"refresh":"R1"}')
    expect(header(calls[2].init, 'Authorization')).toBe('Bearer NEW')
    expect(session.getRefresh()).toBe('R2')
  })

  it('shares one refresh between parallel requests', async () => {
    session.setTokens({ access: 'OLD', refresh: 'R1' })
    let refreshCount = 0
    fetchMock.mockImplementation(async (url: string, init: RequestInit) => {
      if (url.endsWith('/auth/refresh/')) {
        refreshCount += 1
        await new Promise((r) => setTimeout(r, 10))
        return json(200, { access: 'NEW', refresh: 'R2' })
      }
      return header(init, 'Authorization') === 'Bearer NEW'
        ? json(200, { url })
        : json(401, { code: 'token_not_valid', message: 'Expired', fields: {} })
    })

    const results = await Promise.all([api.get('/a/'), api.get('/b/'), api.get('/c/')])

    expect(refreshCount).toBe(1)
    expect(results).toHaveLength(3)
  })

  it('clears the session and calls onAuthLost when refresh fails', async () => {
    session.setTokens({ access: 'OLD', refresh: 'R1' })
    const lost = vi.fn()
    onAuthLost(lost)
    fetchMock
      .mockResolvedValueOnce(json(401, { code: 'token_not_valid', message: 'Expired', fields: {} }))
      .mockResolvedValueOnce(json(401, { code: 'token_not_valid', message: 'Bad refresh', fields: {} }))

    await expect(api.get('/me/')).rejects.toMatchObject({ status: 401, code: 'token_not_valid' })
    expect(lost).toHaveBeenCalledOnce()
    expect(session.getAccess()).toBeNull()
    expect(session.getRefresh()).toBeNull()
  })

  it('maps backend errors to ApiError with fields', async () => {
    session.setTokens({ access: 'A1', refresh: 'R1' })
    fetchMock.mockResolvedValueOnce(
      json(400, { code: 'validation_error', message: 'Check fields.', fields: { price: ['Required.'] } }),
    )
    const error = await api.post('/products/', {}).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 400, code: 'validation_error', fields: { price: ['Required.'] } })
  })

  it('turns a non-JSON server error into a safe ApiError', async () => {
    fetchMock.mockResolvedValueOnce(new Response('<html>Bad gateway</html>', { status: 502 }))
    await expect(api.get('/x/', { anonymous: true })).rejects.toMatchObject({ code: 'http_502' })
  })

  it('reports network failures', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await expect(api.get('/x/', { anonymous: true })).rejects.toMatchObject({
      status: 0,
      code: 'network_error',
    })
  })

  it('login stores tokens and sends no Authorization header', async () => {
    session.setTokens({ access: 'STALE', refresh: 'STALE' })
    fetchMock.mockResolvedValueOnce(json(200, { access: 'A', refresh: 'R' }))
    await login('ali', 'secret')
    expect(header(calls[0].init, 'Authorization')).toBeUndefined()
    expect(session.getAccess()).toBe('A')
    expect(session.getRefresh()).toBe('R')
  })

  it('login with wrong password does not try to refresh', async () => {
    fetchMock.mockResolvedValueOnce(
      json(401, { code: 'no_active_account', message: 'No active account', fields: {} }),
    )
    await expect(login('ali', 'bad')).rejects.toMatchObject({ status: 401 })
    expect(calls).toHaveLength(1)
  })
})
