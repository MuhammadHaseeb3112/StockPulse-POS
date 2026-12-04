import { PanelLeftClose, PanelLeftOpen } from 'lucide-react'
import { NavLink } from 'react-router'
import { useCurrentUser } from '@/features/auth/useMe'
import { cn } from '@/lib/cn'
import { Logo } from './Logo'
import { visibleNavItems } from './nav'

type SidebarProps = {
  collapsed: boolean
  onToggle: () => void
}

/** Desktop / tablet sidebar (ink). Hidden on phones, where BottomNav is used. */
export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const me = useCurrentUser()
  return (
    <aside
      className={cn(
        'sticky top-0 hidden h-dvh shrink-0 flex-col bg-ink text-linen md:flex',
        'transition-[width] duration-200 ease-(--ease-snappy)',
        collapsed ? 'w-[76px]' : 'w-64',
      )}
    >
      <div className={cn('flex h-16 shrink-0 items-center px-4', collapsed && 'justify-center px-0')}>
        <Logo compact={collapsed} />
      </div>
      <div className="tape-divider mx-4 mb-2 shrink-0" />

      <nav
        aria-label="Main"
        className="min-h-0 flex-1 [scrollbar-width:thin] [scrollbar-color:var(--color-ink-600)_transparent] space-y-0.5 overflow-y-auto px-3 py-1"
      >
        {visibleNavItems(me.role).map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            title={collapsed ? label : undefined}
            className={({ isActive }) =>
              cn(
                'group relative flex h-10 items-center gap-3 rounded-xl px-3 text-sm font-semibold transition-colors',
                collapsed && 'justify-center px-0',
                isActive ? 'bg-ink-700 text-thread' : 'text-linen/75 hover:bg-ink-700/60 hover:text-linen',
              )
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <span className="absolute top-2 bottom-2 left-0 w-1 rounded-r-full bg-thread" aria-hidden />
                )}
                <Icon className="size-5 shrink-0" aria-hidden />
                {!collapsed && <span className="truncate">{label}</span>}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <button
        type="button"
        onClick={onToggle}
        className="m-2 flex h-10 shrink-0 items-center justify-center gap-2 rounded-xl text-sm font-semibold text-linen/70 hover:bg-ink-700/60 hover:text-linen"
        aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
      >
        {collapsed ? <PanelLeftOpen className="size-5" /> : <PanelLeftClose className="size-5" />}
        {!collapsed && 'Collapse'}
      </button>
    </aside>
  )
}
