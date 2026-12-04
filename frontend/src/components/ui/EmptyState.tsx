import type { ReactNode } from 'react'
import { HangerIcon } from '@/components/icons/ClothingIcons'
import { cn } from '@/lib/cn'

type EmptyStateProps = {
  title: string
  description?: string
  icon?: ReactNode
  action?: ReactNode
  className?: string
}

/** Friendly "nothing here yet" block with a stitched border and a clothing icon. */
export function EmptyState({ title, description, icon, action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        'stitch-border flex flex-col items-center gap-3 rounded-(--radius-card) bg-surface/60 px-6 py-12 text-center',
        className,
      )}
    >
      <div className="grid size-16 place-items-center rounded-2xl bg-thread-light text-thread-dark dark:bg-thread/15 dark:text-thread">
        {icon ?? <HangerIcon size={34} />}
      </div>
      <h3 className="text-lg font-bold">{title}</h3>
      {description && <p className="max-w-sm text-sm text-muted">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}
