import { cn } from '@/lib/cn'

/** StockPulse mark: a hanger whose hook is a gold thread, with a stitch line below. */
export function Logo({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-2.5', className)}>
      <svg viewBox="0 0 64 64" className="size-9 shrink-0" aria-hidden>
        <rect width="64" height="64" rx="16" className="fill-ink-700" />
        <path
          d="M32 14a5 5 0 0 1 5 5c0 2.2-1.4 3.4-3 4.4-1 .6-2 1.2-2 2.6v1"
          fill="none"
          className="stroke-thread"
          strokeWidth="3.5"
          strokeLinecap="round"
        />
        <path
          d="M32 27 11 41c-2 1.4-1 4 1.4 4h39.2c2.4 0 3.4-2.6 1.4-4L32 27z"
          fill="none"
          className="stroke-linen"
          strokeWidth="3.5"
          strokeLinejoin="round"
        />
        <path
          d="M18 50h28"
          className="stroke-thread"
          strokeWidth="3"
          strokeDasharray="3 3"
          strokeLinecap="round"
        />
      </svg>
      {!compact && (
        <span className="text-lg font-extrabold tracking-tight">
          Stock<span className="text-thread">Pulse</span>
        </span>
      )}
    </span>
  )
}
