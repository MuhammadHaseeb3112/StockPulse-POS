import { scrub } from './sentry'

describe('sentry scrub', () => {
  it('removes passwords, tokens and phone numbers', () => {
    const out = scrub({
      username: 'ali',
      password: 'Strong-pass-77',
      refresh: 'eyJ.x',
      headers: { Authorization: 'Bearer x', 'User-Agent': 'Chrome' },
      customer_phone: '03001234567',
      note: 'call +92 300 1234567 or 0321-7654321',
      items: [{ variant: 1, quantity: '2' }],
    }) as Record<string, unknown>
    expect(out.username).toBe('ali')
    expect(out.password).toBe('[removed]')
    expect(out.refresh).toBe('[removed]')
    expect(out.customer_phone).toBe('[removed]')
    expect(out.headers).toEqual({ Authorization: '[removed]', 'User-Agent': 'Chrome' })
    expect(out.note).toBe('call [removed] or [removed]')
    expect(out.items).toEqual([{ variant: 1, quantity: '2' }])
  })
})
