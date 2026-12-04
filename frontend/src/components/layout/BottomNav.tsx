import { MoreHorizontal } from 'lucide-react'
import { useState } from 'react'
import { NavLink, useLocation } from 'react-router'
import { Modal } from '@/components/ui'
import { cn } from '@/lib/cn'
import { visibleNavItems } from './nav'

/** Phone bottom navigation: Dashboard, Sales, Udhaar, Products, More. */
export function BottomNav() {
  const [moreOpen, setMoreOpen] = useState(false)
  const { pathname } = useLocation()
  const items = visibleNavItems()
  const main = items.filter((item) => item.mobile)
  const rest = items.filter((item) => !item.mobile)
  const moreActive = rest.some((item) => pathname.startsWith(item.to))

  const tabClass = (active: boolean) =>
    cn(
      'flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 text-[11px] font-semibold',
      active ? 'text-thread' : 'text-linen/70',
    )

  return (
    <>
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-30 flex border-t border-ink-700 bg-ink pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        {main.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => tabClass(isActive)}>
            <Icon className="size-5" aria-hidden />
            {label}
          </NavLink>
        ))}
        <button type="button" className={tabClass(moreActive)} onClick={() => setMoreOpen(true)}>
          <MoreHorizontal className="size-5" aria-hidden />
          More
        </button>
      </nav>

      <Modal open={moreOpen} onOpenChange={setMoreOpen} title="More">
        <div className="grid grid-cols-3 gap-3">
          {rest.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setMoreOpen(false)}
              className={({ isActive }) =>
                cn(
                  'flex flex-col items-center gap-2 rounded-2xl border border-line p-3 text-center text-sm font-semibold',
                  isActive ? 'border-thread bg-thread-light text-thread-dark' : 'bg-surface',
                )
              }
            >
              <Icon className="size-6" aria-hidden />
              {label}
            </NavLink>
          ))}
        </div>
      </Modal>
    </>
  )
}
