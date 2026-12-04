import { cn } from '@/lib/cn'

/** Loading indicator: a thread spool turning. */
export function Spinner({ className, label = 'Loading' }: { className?: string; label?: string }) {
  return (
    <span role="status" className={cn('inline-flex items-center gap-2 text-muted', className)}>
      <span
        className="size-5 animate-spin rounded-full border-2 border-thread/30 border-t-thread"
        aria-hidden
      />
      <span className="sr-only">{label}</span>
    </span>
  )
}
