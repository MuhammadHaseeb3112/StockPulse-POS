import { Suspense, useState, type ReactNode } from 'react'
import { Navigate, Outlet, useLocation, useNavigate } from 'react-router'
import { Button, Spinner } from '@/components/ui'
import { useMe } from '@/features/auth/useMe'
import { logout } from '@/lib/api'
import { errorMessage } from '@/lib/errors'
import { Logo } from './Logo'
import { BottomNav } from './BottomNav'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'

const COLLAPSE_KEY = 'sp.sidebarCollapsed'

function readCollapsed(): boolean {
  try {
    const saved = window.localStorage.getItem(COLLAPSE_KEY)
    if (saved !== null) return saved === '1'
  } catch {
    /* ignore */
  }
  // Tablets start with the icon-only sidebar.
  return typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 1279px)').matches
}

function FullScreen({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-dvh place-items-center p-6">
      <div className="flex flex-col items-center gap-4 text-center">
        <Logo />
        {children}
      </div>
    </div>
  )
}

/**
 * Layout for every logged-in screen. Loads the user first (`/auth/me/`), sends them to the
 * password screen when a new password is required, then shows sidebar / top bar / bottom nav.
 */
export function AppShell() {
  const navigate = useNavigate()
  const me = useMe()

  if (me.isPending) {
    return (
      <FullScreen>
        <Spinner label="Opening your store" />
      </FullScreen>
    )
  }
  if (me.isError) {
    return (
      <FullScreen>
        <p className="max-w-sm text-muted">{errorMessage(me.error)}</p>
        <div className="flex gap-2">
          <Button onClick={() => void me.refetch()}>Try again</Button>
          <Button
            variant="secondary"
            onClick={() => void logout().then(() => navigate('/login', { replace: true }))}
          >
            Log out
          </Button>
        </div>
      </FullScreen>
    )
  }
  if (me.data.must_change_password) return <Navigate to="/change-password" replace />
  return <ShellLayout />
}

function ShellLayout() {
  const [collapsed, setCollapsed] = useState(readCollapsed)
  const location = useLocation()

  const toggle = () => {
    setCollapsed((value) => {
      try {
        window.localStorage.setItem(COLLAPSE_KEY, value ? '0' : '1')
      } catch {
        /* ignore */
      }
      return !value
    })
  }

  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        className="sr-only z-50 rounded-xl bg-thread px-4 py-2 font-semibold text-ink focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <Sidebar collapsed={collapsed} onToggle={toggle} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar />
        <main id="main" className="flex-1 px-4 pt-5 pb-24 md:px-6 md:pb-8">
          {/* CSS page transition (no animation library on work screens, keeps billing light). */}
          <div key={location.pathname} className="animate-rise-in">
            <Suspense fallback={<Spinner className="m-8" />}>
              <Outlet />
            </Suspense>
          </div>
        </main>
      </div>
      <BottomNav />
    </div>
  )
}
