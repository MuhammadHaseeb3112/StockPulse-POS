import { Building2, Landmark, Store as StoreIcon, Users } from 'lucide-react'
import { NavLink, Outlet } from 'react-router'
import { useCurrentUser } from '@/features/auth/useMe'
import { cn } from '@/lib/cn'

const TABS = [
  { to: '/settings/store', label: 'Store', icon: StoreIcon },
  { to: '/settings/branches', label: 'Branches', icon: Building2 },
  { to: '/settings/payment-accounts', label: 'Payment accounts', icon: Landmark },
  { to: '/settings/staff', label: 'Staff', icon: Users },
]

/** Settings area (manager and owner). Only the owner can change store, branches and accounts. */
export function SettingsLayout() {
  const me = useCurrentUser()
  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div>
        <p className="text-sm font-semibold text-accent-text">{me.store.name}</p>
        <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Settings</h1>
      </div>
      <nav aria-label="Settings" className="-mx-4 overflow-x-auto px-4 md:mx-0 md:px-0">
        <div className="inline-flex gap-1 rounded-2xl border border-line bg-surface p-1">
          {TABS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  'flex h-10 items-center gap-2 rounded-xl px-4 text-sm font-semibold whitespace-nowrap transition-colors',
                  isActive
                    ? 'bg-ink text-linen dark:bg-thread dark:text-ink'
                    : 'text-muted hover:bg-surface-2',
                )
              }
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </NavLink>
          ))}
        </div>
      </nav>
      <Outlet />
    </div>
  )
}

export function OwnerOnlyNote() {
  return (
    <p className="rounded-xl border border-line bg-surface-2 px-4 py-3 text-sm text-muted">
      Only the owner can change these. You can view them.
    </p>
  )
}
