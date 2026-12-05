import { useQueryClient } from '@tanstack/react-query'
import { LogIn } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { ApiError, login } from '@/lib/api'
import { session } from '@/lib/session'
import { AuthLayout, authCardClass } from '../components/AuthLayout'
import { PasswordToggle } from '../components/PasswordToggle'

/** Public demo server only (build with VITE_DEMO_MODE=true): one-tap demo logins. */
const DEMO_MODE = String(import.meta.env.VITE_DEMO_MODE ?? '').toLowerCase() === 'true'
const DEMO_PASSWORD = 'Demo@12345'
const DEMO_LOGINS = [
  { role: 'Owner', username: 'demo' },
  { role: 'Manager', username: 'demo_manager' },
  { role: 'Cashier', username: 'demo_cashier' },
]

type LocationState = { from?: string; expired?: boolean } | null

const LOGIN_ERRORS: Record<string, string> = {
  no_active_account: 'Wrong username or password.',
  store_inactive: 'This store is not active. Please contact StockPulse support.',
  no_store: 'This account cannot use the app.',
  throttled: 'Too many tries. Please wait a minute and try again.',
  too_many_attempts: 'Too many wrong passwords. Try again in 15 minutes.',
}

export default function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const client = useQueryClient()
  const state = location.state as LocationState
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<string | null>(
    state?.expired ? 'Your session ended. Please log in again.' : null,
  )
  const [loading, setLoading] = useState(false)

  if (session.isLoggedIn() && !state?.expired) return <Navigate to="/" replace />

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!username.trim() || !password) {
      setError('Enter your username and password.')
      return
    }
    setLoading(true)
    setError(null)
    try {
      const result = await login(username.trim(), password)
      client.clear() // never show data of a previous user
      if (result.must_change_password) navigate('/change-password', { replace: true })
      else navigate(state?.from ?? '/', { replace: true })
    } catch (err) {
      if (err instanceof ApiError) setError(LOGIN_ERRORS[err.code] ?? err.message)
      else setError('Something went wrong. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout>
      <form onSubmit={onSubmit} noValidate className={authCardClass}>
        <h1 className="text-2xl font-extrabold tracking-tight">Welcome back</h1>
        <p className="mt-1 text-sm text-muted">Log in to open your store.</p>
        <div className="tape-divider my-5" />

        <div className="space-y-4">
          <Input
            label="Username"
            name="username"
            autoComplete="username"
            autoFocus
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
          <Input
            label="Password"
            name="password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            suffix={<PasswordToggle shown={showPassword} onToggle={() => setShowPassword((v) => !v)} />}
          />
        </div>

        {error && (
          <p
            role="alert"
            className="mt-4 rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon"
          >
            {error}
          </p>
        )}

        <Button type="submit" size="lg" className="mt-6 w-full" loading={loading}>
          {!loading && <LogIn className="size-5" aria-hidden />}
          Log in
        </Button>
        {DEMO_MODE ? (
          <div className="mt-5 rounded-2xl border border-dashed border-thread p-3">
            <p className="text-center text-xs font-semibold text-muted">
              Demo store · try it as (password {DEMO_PASSWORD})
            </p>
            <div className="mt-2 grid grid-cols-3 gap-2">
              {DEMO_LOGINS.map((d) => (
                <Button
                  key={d.username}
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setUsername(d.username)
                    setPassword(DEMO_PASSWORD)
                    setError(null)
                  }}
                >
                  {d.role}
                </Button>
              ))}
            </div>
            <p className="mt-2 text-center text-xs text-muted">Demo data resets every night.</p>
          </div>
        ) : (
          <p className="mt-4 text-center text-xs text-muted">Forgot your password? Ask your store owner.</p>
        )}
      </form>
    </AuthLayout>
  )
}
