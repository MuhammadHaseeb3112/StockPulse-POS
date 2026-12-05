import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { formatMoney } from '@/lib/money'

/** Right-aligned money; negative values in maroon. */
export function Money({
  value,
  strong,
  className,
}: {
  value: string | null | undefined
  strong?: boolean
  className?: string
}) {
  if (value === null || value === undefined) return <span className="text-muted">—</span>
  return (
    <span
      className={cn(
        'num whitespace-nowrap',
        strong && 'font-bold',
        Number(value) < 0 && 'text-maroon dark:text-red-300',
        className,
      )}
    >
      {formatMoney(value)}
    </span>
  )
}

/** A line of a money statement: label on the left, amount on the right. */
export function StatementLine({
  label,
  value,
  sign,
  total,
  hint,
}: {
  label: string
  value: string
  sign?: '+' | '−' | '='
  total?: boolean
  hint?: ReactNode
}) {
  return (
    <div
      className={cn(
        'flex items-baseline justify-between gap-4 py-2',
        total && 'border-t-2 border-ink/80 dark:border-linen/60',
      )}
    >
      <div>
        <p className={cn('text-sm', total ? 'font-bold' : 'text-muted')}>
          {sign && <span className="mr-2 inline-block w-3 font-bold text-text">{sign}</span>}
          {label}
        </p>
        {hint && <p className="ml-5 text-xs text-muted">{hint}</p>}
      </div>
      <Money value={value} strong={total} className={total ? 'text-lg' : ''} />
    </div>
  )
}

export function ReportSection({
  title,
  action,
  children,
  className,
}: {
  title: ReactNode
  action?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section
      className={cn(
        'min-w-0 space-y-3 rounded-(--radius-card) border border-line bg-surface p-4 sm:p-5',
        className,
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-bold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  )
}

export function ReportError({ message }: { message: string }) {
  return (
    <p role="alert" className="rounded-xl bg-maroon-light px-4 py-3 text-sm font-semibold text-maroon">
      {message}
    </p>
  )
}
