import * as Menu from '@radix-ui/react-dropdown-menu'
import { useQueryClient } from '@tanstack/react-query'
import { Check, ChevronDown, KeyRound, LogOut, Moon, Search, Store, Sun } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useCurrentUser } from '@/features/auth/useMe'
import { logout } from '@/lib/api'
import { cn } from '@/lib/cn'
import { session } from '@/lib/session'
import { applyTheme, getTheme, type ThemeMode } from '@/lib/theme'
import { ROLE_LABELS } from '@/lib/types'
import { Logo } from './Logo'

const menuContent =
  'z-50 min-w-56 animate-rise-in rounded-2xl border border-line bg-surface p-1.5 text-text shadow-(--shadow-lift)'
const menuItem =
  'flex h-11 cursor-pointer items-center gap-2 rounded-xl px-3 text-sm font-semibold outline-none data-highlighted:bg-surface-2'

function initials(name: string) {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase())
      .join('') || '?'
  )
}

/** Branch switcher: changes X-Branch-Id and reloads data for the new branch. */
function BranchSwitcher() {
  const me = useCurrentUser()
  const client = useQueryClient()
  const [branchId, setBranchId] = useState(() => Number(session.getBranchId()))
  const current = me.branches.find((b) => b.id === branchId) ?? me.branches[0]

  const choose = (id: number) => {
    if (id === branchId) return
    session.setBranchId(id)
    setBranchId(id)
    // Everything except the user itself depends on the branch.
    void client.invalidateQueries({ predicate: (q) => q.queryKey[0] !== 'me' })
  }

  const label = (
    <>
      <Store className="size-4 shrink-0 text-accent-text" aria-hidden />
      <span className="max-w-32 truncate sm:max-w-48">{current?.name ?? 'No branch'}</span>
    </>
  )
  const box =
    'flex h-11 items-center gap-2 rounded-xl border border-line bg-surface px-3 text-sm font-semibold'

  if (me.branches.length <= 1) {
    return (
      <div className={box} title="Your branch">
        {label}
      </div>
    )
  }

  return (
    <Menu.Root>
      <Menu.Trigger className={cn(box, 'hover:bg-surface-2')} aria-label="Change branch">
        {label}
        <ChevronDown className="size-4 text-muted" aria-hidden />
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content align="start" sideOffset={8} className={menuContent}>
          <Menu.Label className="px-3 py-2 text-xs font-bold tracking-wide text-muted uppercase">
            Working branch
          </Menu.Label>
          {me.branches.map((branch) => (
            <Menu.Item key={branch.id} onSelect={() => choose(branch.id)} className={menuItem}>
              <span className="flex-1">{branch.name}</span>
              <span className="text-xs text-muted">{branch.code}</span>
              {branch.id === current?.id && <Check className="size-4 text-fern" aria-label="Selected" />}
            </Menu.Item>
          ))}
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  )
}

/** Top bar: branch switcher, search, theme toggle, user menu. */
export function TopBar() {
  const me = useCurrentUser()
  const navigate = useNavigate()
  const client = useQueryClient()
  const [theme, setTheme] = useState<ThemeMode>(getTheme)

  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark'
    applyTheme(next)
    setTheme(next)
  }

  const handleLogout = async () => {
    await logout()
    client.clear()
    navigate('/login', { replace: true })
  }

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-bg/85 px-4 backdrop-blur md:px-6">
      <Logo compact className="md:hidden" />

      <BranchSwitcher />

      <label className="relative ml-auto hidden max-w-md flex-1 lg:block">
        <span className="sr-only">Search</span>
        <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
        <input
          type="search"
          placeholder="Search products, bills, customers…"
          className="h-11 w-full rounded-xl border border-line bg-surface pr-3 pl-9 text-sm outline-none focus:border-thread focus:ring-2 focus:ring-thread/25"
        />
      </label>

      <div className="ml-auto flex items-center gap-1 lg:ml-0">
        <button
          type="button"
          onClick={toggleTheme}
          className="grid size-11 place-items-center rounded-xl text-muted hover:bg-surface-2"
          aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
        >
          {theme === 'dark' ? <Sun className="size-5" /> : <Moon className="size-5" />}
        </button>

        <Menu.Root>
          <Menu.Trigger
            className="grid size-11 place-items-center rounded-full bg-ink text-sm font-bold text-linen dark:bg-thread dark:text-ink"
            aria-label="User menu"
          >
            {initials(me.full_name)}
          </Menu.Trigger>
          <Menu.Portal>
            <Menu.Content align="end" sideOffset={8} className={menuContent}>
              <div className="px-3 py-2">
                <p className="font-bold">{me.full_name}</p>
                <p className="text-sm text-muted">
                  {ROLE_LABELS[me.role]} · {me.store.name}
                </p>
              </div>
              <Menu.Separator className="my-1 h-px bg-line" />
              <Menu.Item onSelect={() => navigate('/account/password')} className={menuItem}>
                <KeyRound className="size-4" /> Change password
              </Menu.Item>
              <Menu.Item
                onSelect={() => void handleLogout()}
                className={cn(menuItem, 'data-highlighted:bg-maroon-light data-highlighted:text-maroon')}
              >
                <LogOut className="size-4" /> Log out
              </Menu.Item>
            </Menu.Content>
          </Menu.Portal>
        </Menu.Root>
      </div>
    </header>
  )
}
