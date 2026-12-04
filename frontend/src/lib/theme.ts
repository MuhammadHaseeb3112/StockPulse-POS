/** Light / dark mode. Stored per browser; light is the default. */

const KEY = 'sp.theme'
export type ThemeMode = 'light' | 'dark'

export function getTheme(): ThemeMode {
  try {
    return window.localStorage.getItem(KEY) === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

export function applyTheme(mode: ThemeMode) {
  document.documentElement.classList.toggle('dark', mode === 'dark')
  try {
    window.localStorage.setItem(KEY, mode)
  } catch {
    /* ignore */
  }
}
