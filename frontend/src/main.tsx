import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
// Direct imports (not the ui barrel) keep dialogs and menus out of the first download.
import { Toaster } from './components/ui/Toast'
import { ApiError } from './lib/api'
import { initSentry } from './lib/sentry'
import { applyTheme, getTheme } from './lib/theme'
import './styles/index.css'

applyTheme(getTheme())
initSentry() // does nothing unless the app was built with VITE_SENTRY_DSN

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      // Do not retry business / auth errors; retry network errors twice.
      retry: (count, error) =>
        !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 2,
    },
    mutations: { retry: false },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
      <Toaster />
    </QueryClientProvider>
  </StrictMode>,
)
