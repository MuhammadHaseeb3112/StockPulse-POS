import { formatMoney } from '@/lib/money'
import { barHeights } from '../dashboard'

type Row = { date: string; sales: string; returns: string }

function dayLabel(date: string, long: boolean): string {
  const d = new Date(`${date}T00:00:00`)
  return long
    ? d.toLocaleDateString('en-PK', { day: 'numeric', month: 'short' })
    : d.toLocaleDateString('en-PK', { weekday: 'short' })
}

/** Light bar chart (no chart library): sales per day, returns shown at the foot of each bar. */
export function SalesBarChart({ rows }: { rows: Row[] }) {
  const heights = barHeights(rows.map((r) => r.sales))
  const many = rows.length > 10
  const step = many ? Math.ceil(rows.length / 6) : 1
  return (
    <figure className="space-y-2">
      <div
        className="flex h-44 items-end gap-[3px] border-b border-line sm:gap-1.5"
        role="img"
        aria-label={`Sales for the last ${rows.length} days`}
      >
        {rows.map((row, i) => {
          const returnsShare =
            Number(row.sales) > 0 ? Math.min(1, Number(row.returns) / Number(row.sales)) : 0
          const last = i === rows.length - 1
          return (
            <div
              key={row.date}
              className="group relative flex h-full flex-1 items-end"
              title={`${dayLabel(row.date, true)}: sales ${formatMoney(row.sales)}, returns ${formatMoney(row.returns)}`}
            >
              <div
                className={
                  'relative w-full overflow-hidden rounded-t-md transition-[height] duration-500 ' +
                  (last
                    ? 'bg-thread'
                    : 'bg-ink/80 group-hover:bg-ink dark:bg-linen/60 dark:group-hover:bg-linen')
                }
                style={{ height: `${heights[i]}%` }}
              >
                {returnsShare > 0 && (
                  <span
                    className="absolute inset-x-0 bottom-0 bg-maroon/80"
                    style={{ height: `${returnsShare * 100}%` }}
                  />
                )}
              </div>
            </div>
          )
        })}
      </div>
      <div className="flex gap-[3px] text-[11px] text-muted sm:gap-1.5">
        {rows.map((row, i) => (
          <span key={row.date} className="flex flex-1 justify-center overflow-visible whitespace-nowrap">
            {i % step === 0 || i === rows.length - 1 ? dayLabel(row.date, many) : ''}
          </span>
        ))}
      </div>
      <figcaption className="flex gap-4 text-xs text-muted">
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm bg-ink/80 dark:bg-linen/60" /> Sales
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm bg-thread" /> Today
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm bg-maroon/80" /> Returns
        </span>
      </figcaption>
    </figure>
  )
}

/** Horizontal bars for the best categories. */
export function CategoryBars({ rows }: { rows: { name: string; sales: string }[] }) {
  const widths = barHeights(rows.map((r) => r.sales))
  return (
    <ul className="space-y-3">
      {rows.map((row, i) => (
        <li key={row.name} className="space-y-1">
          <div className="flex justify-between gap-3 text-sm">
            <span className="truncate font-semibold">{row.name}</span>
            <span className="num text-muted">{formatMoney(row.sales)}</span>
          </div>
          <div className="h-2.5 overflow-hidden rounded-full bg-surface-2">
            <div className="h-full rounded-full bg-thread" style={{ width: `${widths[i]}%` }} />
          </div>
        </li>
      ))}
    </ul>
  )
}
