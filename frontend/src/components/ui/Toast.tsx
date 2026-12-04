import { CheckCircle2, CircleAlert, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { cn } from '@/lib/cn'
import { removeToast, subscribeToasts, type ToastItem } from './toast-store'

/** Place once in the app (main.tsx). */
export function Toaster() {
  const [list, setList] = useState<ToastItem[]>([])
  useEffect(() => subscribeToasts(setList), [])

  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed inset-x-0 bottom-20 z-[60] flex flex-col items-center gap-2 px-4 md:bottom-6"
    >
      {list.map((t) => (
        <div
          key={t.id}
          role={t.tone === 'error' ? 'alert' : 'status'}
          className={cn(
            'pointer-events-auto flex w-full max-w-sm animate-rise-in items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold shadow-(--shadow-lift)',
            t.tone === 'success' ? 'bg-ink text-linen' : 'bg-maroon text-white',
          )}
        >
          {t.tone === 'success' ? (
            <CheckCircle2 className="size-5 shrink-0 text-thread" aria-hidden />
          ) : (
            <CircleAlert className="size-5 shrink-0" aria-hidden />
          )}
          <span className="flex-1">{t.message}</span>
          <button
            type="button"
            onClick={() => removeToast(t.id)}
            aria-label="Close"
            className="opacity-70 hover:opacity-100"
          >
            <X className="size-4" />
          </button>
        </div>
      ))}
    </div>
  )
}
