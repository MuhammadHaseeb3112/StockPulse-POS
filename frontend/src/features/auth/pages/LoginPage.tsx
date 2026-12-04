import { Eye, EyeOff, LogIn } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router'
import { Logo } from '@/components/layout/Logo'
import { Button, Input } from '@/components/ui'
import { ApiError, login } from '@/lib/api'
import { session } from '@/lib/session'
import { LoginHero } from '../components/LoginHero'

type LocationState = { from?: string; expired?: boolean } | null

export default function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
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
      await login(username.trim(), password)
      navigate(state?.from ?? '/', { replace: true })
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setError('Wrong username or password.')
      else if (err instanceof ApiError) setError(err.message)
      else setError('Something went wrong. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      {/* Brand panel with the 3D fabric roll */}
      <section className="relative flex flex-col overflow-hidden bg-ink text-linen">
        <div
          className="pointer-events-none absolute inset-0 opacity-60"
          style={{
            backgroundImage:
              'radial-gradient(circle at 30% 20%, rgb(200 150 62 / 0.22), transparent 55%), radial-gradient(circle at 80% 90%, rgb(142 42 59 / 0.25), transparent 50%)',
          }}
          aria-hidden
        />
        <div className="relative z-10 flex items-center justify-between p-5 lg:p-8">
          <Logo />
        </div>
        <div className="relative z-10 mx-auto h-56 w-full max-w-xl sm:h-72 lg:h-auto lg:flex-1">
          <LoginHero />
        </div>
        <div className="relative z-10 hidden p-8 lg:block">
          <p className="max-w-md text-3xl leading-tight font-extrabold">
            Every piece, every meter, <span className="text-thread">every rupee</span> — in one place.
          </p>
          <div className="tape-divider mt-5 max-w-md" />
          <p className="mt-4 max-w-md text-linen/70">
            Billing, stock, udhaar and reports made for clothing stores.
          </p>
        </div>
      </section>

      {/* Login form */}
      <section className="flex items-start justify-center px-5 py-8 sm:items-center lg:px-12">
        <form
          onSubmit={onSubmit}
          noValidate
          className="w-full max-w-sm animate-rise-in rounded-3xl border border-line bg-surface p-6 shadow-(--shadow-card) sm:p-8"
        >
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
              suffix={
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="-mr-1 grid size-9 place-items-center rounded-lg hover:bg-surface-2"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              }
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
          <p className="mt-4 text-center text-xs text-muted">Forgot your password? Ask your store owner.</p>
        </form>
      </section>
    </div>
  )
}
