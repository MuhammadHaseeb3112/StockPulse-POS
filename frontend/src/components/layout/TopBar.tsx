import * as Menu from '@radix-ui/react-dropdown-menu'
import { LogOut, Moon, Search, Store, Sun, UserRound } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { logout } from '@/lib/api'
import { cn } from '@/lib/cn'
import { applyTheme, getTheme, type ThemeMode } from '@/lib/theme'
import { Logo } from './Logo'

/**
 * Top bar: branch switcher, search, theme toggle, user menu.
 * The branch list and the user's name come from the API in Phase 1A (`/me`, `/branches`).
 */
export function TopBar() {
  const navigate = useNavigate()
  const [theme, setTheme] = useState<ThemeMode>(getTheme)

  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark'
    applyTheme(next)
    setTheme(next)
  }

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-bg/85 px-4 backdrop-blur md:px-6">
      <Logo compact className="md:hidden" />

      <button
        type="button"
        className="flex h-11 items-center gap-2 rounded-xl border border-line bg-surface px-3 text-sm font-semibold"
        title="Branch (switching arrives in Phase 1A)"
      >
        <Store className="size-4 text-accent-text" aria-hidden />
        <span className="hidden sm:inline">Branch</span>
      </button>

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
            className="grid size-11 place-items-center rounded-full bg-ink text-linen dark:bg-thread dark:text-ink"
            aria-label="User menu"
          >
            <UserRound className="size-5" />
          </Menu.Trigger>
          <Menu.Portal>
            <Menu.Content
              align="end"
              sideOffset={8}
              className="z-50 min-w-48 animate-rise-in rounded-2xl border border-line bg-surface p-1.5 text-text shadow-(--shadow-lift)"
            >
              <Menu.Item
                onSelect={handleLogout}
                className={cn(
                  'flex h-11 cursor-pointer items-center gap-2 rounded-xl px-3 text-sm font-semibold outline-none',
                  'data-highlighted:bg-maroon-light data-highlighted:text-maroon',
                )}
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
