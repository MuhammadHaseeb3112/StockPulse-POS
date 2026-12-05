/**
 * Optional error tracking. Only when the app was built with VITE_SENTRY_DSN is the Sentry code
 * downloaded at all (its own chunk); otherwise nothing loads.
 * Passwords, tokens and customer phone numbers are removed before a report is sent.
 */

const SECRET_KEY = /password|token|secret|cookie|authorization|^access$|^refresh$/i
const PHONE_KEY = /^(phone|customer_phone|mobile)$/i
// Pakistani mobile numbers: 03001234567, 0300-1234567, +92 300 1234567, 923001234567.
const PHONE = /(?:\+?92[\s-]?|0)3\d{2}[\s-]?\d{7}/g
const REMOVED = '[removed]'

export function scrub(value: unknown, key = ''): unknown {
  if (key && SECRET_KEY.test(key)) return REMOVED
  if (key && PHONE_KEY.test(key)) return REMOVED
  if (typeof value === 'string') return value.replace(PHONE, REMOVED)
  if (Array.isArray(value)) return value.map((v) => scrub(v))
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, scrub(v, k)]))
  }
  return value
}

export function initSentry() {
  const dsn = import.meta.env.VITE_SENTRY_DSN as string | undefined
  if (!dsn) return
  void import('@sentry/react').then((Sentry) => {
    Sentry.init({
      dsn,
      sendDefaultPii: false,
      tracesSampleRate: 0,
      beforeSend(event) {
        const clean = scrub(event) as typeof event
        if (clean.user) clean.user = { id: clean.user.id }
        return clean
      },
      beforeBreadcrumb(crumb) {
        return scrub(crumb) as typeof crumb
      },
    })
  })
}
