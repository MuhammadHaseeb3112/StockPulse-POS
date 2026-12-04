import { useEffect, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router'
import { onAuthLost } from '@/lib/api'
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

/** Layout for every logged-in screen: sidebar (desktop/tablet), top bar, bottom nav (phone). */
export function AppShell() {
  const [collapsed, setCollapsed] = useState(readCollapsed)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    onAuthLost(() => navigate('/login', { replace: true, state: { expired: true } }))
    return () => onAuthLost(null)
  }, [navigate])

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
            <Outlet />
          </div>
        </main>
      </div>
      <BottomNav />
    </div>
  )
}
