import type { HTMLAttributes } from 'react'
import { cn } from '@/lib/cn'

const tones = {
  neutral: 'bg-surface-2 text-text',
  paid: 'bg-fern-light text-fern dark:bg-fern/25 dark:text-emerald-200',
  partial: 'bg-thread-light text-thread-dark dark:bg-thread/20 dark:text-thread',
  unpaid: 'bg-maroon-light text-maroon dark:bg-maroon/30 dark:text-red-200',
  voided: 'bg-ink-100 text-ink-600 line-through dark:bg-ink-700 dark:text-ink-100',
  promo: 'bg-thread text-ink',
} as const

export type BadgeTone = keyof typeof tones

export function Badge({
  tone = 'neutral',
  className,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-bold tracking-wide uppercase',
        tones[tone],
        className,
      )}
      {...props}
    />
  )
}
