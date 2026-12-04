import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '@/lib/cn'

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'rounded-(--radius-card) border border-line bg-surface shadow-(--shadow-card)',
        className,
      )}
      {...props}
    />
  )
}

type StatCardProps = {
  label: string
  /** Already formatted value, e.g. formatMoney("45200.00"). */
  value: string
  icon?: ReactNode
  hint?: string
  tone?: 'default' | 'good' | 'bad'
  className?: string
}

export function StatCard({ label, value, icon, hint, tone = 'default', className }: StatCardProps) {
  return (
    <Card
      className={cn(
        'flex flex-col gap-2 p-4 transition-shadow duration-200 hover:shadow-(--shadow-lift)',
        className,
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-muted">{label}</span>
        {icon && <span className="text-accent-text">{icon}</span>}
      </div>
      <span
        className={cn(
          'num text-2xl font-extrabold tracking-tight',
          tone === 'good' && 'text-fern dark:text-emerald-300',
          tone === 'bad' && 'text-maroon dark:text-red-300',
        )}
      >
        {value}
      </span>
      {hint && <span className="text-xs text-muted">{hint}</span>}
    </Card>
  )
}
