import { ChevronDown, MessageCircle, Search } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { Button, EmptyState, Input, Spinner } from '@/components/ui'
import { FabricRollIcon } from '@/components/icons/ClothingIcons'
import { useCurrentUser } from '@/features/auth/useMe'
import { useDebounced } from '@/features/sales/useDebounced'
import { waLink } from '@/features/sales/whatsapp'
import { usePaymentAccounts } from '@/features/settings/api'
import { cn } from '@/lib/cn'
import { errorMessage } from '@/lib/errors'
import { formatMoney } from '@/lib/money'
import type { UdhaarCustomerRow, UdhaarStatus } from '@/lib/types'
import { useUdhaarReport, type Scope } from '../api'
import { Money, ReportError } from '../components/ReportBits'
import { customerReminderText } from '../ranges'

const STATUS_OF_BUCKET: Record<string, UdhaarStatus> = {
  not_due: 'not_due',
  due_today: 'due_today',
  late_1_30: 'overdue',
  late_31_60: 'overdue',
  late_61_90: 'overdue',
  late_90: 'overdue',
}

function lateTone(days: number) {
  if (days > 30) return 'bg-maroon text-linen'
  if (days > 0) return 'bg-maroon-light text-maroon dark:bg-maroon/30 dark:text-red-200'
  return 'bg-thread-light text-thread-dark dark:bg-thread/20 dark:text-thread'
}

function CustomerCard({ row, storeName }: { row: UdhaarCustomerRow; storeName: string }) {
  const [open, setOpen] = useState(false)
  const accounts = usePaymentAccounts()
  const text = customerReminderText(row, storeName, accounts.data ?? [])
  return (
    <li className="rounded-2xl border border-line bg-surface">
      <div className="flex items-center gap-3 p-3 sm:p-4">
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className="flex min-w-0 flex-1 items-center gap-3 text-left"
        >
          <ChevronDown
            className={cn('size-4 shrink-0 text-muted transition-transform', open && 'rotate-180')}
            aria-hidden
          />
          <span className="min-w-0">
            <span className="block truncate font-semibold">{row.name || 'Customer'}</span>
            <span className="block truncate text-xs text-muted">
              {row.phone} · {row.bills.length} bill{row.bills.length === 1 ? '' : 's'}
            </span>
          </span>
        </button>
        <span
          className={cn(
            'hidden rounded-full px-2.5 py-0.5 text-xs font-bold sm:inline',
            lateTone(row.max_days_late),
          )}
        >
          {row.max_days_late > 0
            ? `${row.max_days_late} days late`
            : row.oldest_due_date
              ? 'On time'
              : 'No due date'}
        </span>
        <Money value={row.balance} strong className="text-right" />
        <Button asChild variant="ghost" size="sm" aria-label={`Send WhatsApp reminder to ${row.name}`}>
          <a href={waLink(text, row.phone)} target="_blank" rel="noreferrer">
            <MessageCircle className="size-4 text-fern" aria-hidden />
            <span className="hidden sm:inline">Remind</span>
          </a>
        </Button>
      </div>
      {open && (
        <ul className="divide-y divide-line border-t border-line">
          {row.bills.map((b) => (
            <li key={b.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2.5 text-sm">
              <Link to={`/sales/${b.id}`} className="font-mono text-xs font-semibold hover:underline">
                {b.number}
              </Link>
              <span className="text-muted">
                {new Date(b.created_at).toLocaleDateString('en-PK', { dateStyle: 'medium' })}
              </span>
              <span className="text-muted">
                Total {formatMoney(b.total)} · paid {formatMoney(b.paid_total)}
              </span>
              <span className={cn('rounded-full px-2 py-0.5 text-xs font-bold', lateTone(b.days_late))}>
                {b.due_date
                  ? b.days_late > 0
                    ? `${b.days_late}d late`
                    : `Due ${b.due_date}`
                  : 'No due date'}
              </span>
              <Money value={b.balance_due} strong className="ml-auto" />
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

export function UdhaarTab({ scope }: { scope: Scope }) {
  const me = useCurrentUser()
  const [status, setStatus] = useState<UdhaarStatus>('')
  const [search, setSearch] = useState('')
  const q = useDebounced(search.trim(), 300)
  const report = useUdhaarReport(scope, status, q)
  const r = report.data

  return (
    <div className="space-y-5">
      {report.isPending ? (
        <Spinner />
      ) : !r ? (
        <ReportError message={errorMessage(report.error)} />
      ) : (
        <>
          <div className="dark:bg-ink-800 rounded-(--radius-card) bg-ink p-5 text-linen">
            <p className="text-sm font-semibold text-thread">Udhaar outstanding</p>
            <p className="num mt-1 text-3xl font-extrabold sm:text-4xl">{formatMoney(r.total.amount)}</p>
            <p className="mt-1 text-sm text-linen/75">
              {r.total.customers} customer{r.total.customers === 1 ? '' : 's'} · {r.total.bills} bill
              {r.total.bills === 1 ? '' : 's'}
              {status && ' (filtered)'}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
            {r.aging.map((a) => {
              const s = STATUS_OF_BUCKET[a.key]
              const active = status === s
              return (
                <button
                  key={a.key}
                  type="button"
                  onClick={() => setStatus(active ? '' : s)}
                  aria-pressed={active}
                  className={cn(
                    'rounded-2xl border p-3 text-left transition-colors',
                    active
                      ? 'border-thread bg-thread-light dark:bg-thread/15'
                      : 'border-line bg-surface hover:border-thread/60',
                  )}
                >
                  <p className="text-xs font-semibold text-muted">{a.label}</p>
                  <p
                    className={cn(
                      'num mt-1 font-bold',
                      a.key.startsWith('late') && Number(a.amount) > 0 && 'text-maroon dark:text-red-300',
                    )}
                  >
                    {formatMoney(a.amount)}
                  </p>
                  <p className="text-xs text-muted">
                    {a.bills} bill{a.bills === 1 ? '' : 's'}
                  </p>
                </button>
              )
            })}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Input
              className="min-w-56 flex-1"
              prefix={<Search className="size-4" aria-hidden />}
              placeholder="Customer name, mobile or bill no."
              aria-label="Search udhaar"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {status && (
              <Button variant="secondary" size="sm" onClick={() => setStatus('')}>
                Show all
              </Button>
            )}
          </div>

          {r.customers.length === 0 ? (
            <EmptyState
              icon={<FabricRollIcon size={34} />}
              title="No udhaar here"
              description={q || status ? 'Nothing matches this filter.' : 'Every bill is fully paid.'}
            />
          ) : (
            <ul className={cn('space-y-2 transition-opacity', report.isPlaceholderData && 'opacity-60')}>
              {r.customers.map((row) => (
                <CustomerCard key={`${row.customer}-${row.phone}`} row={row} storeName={me.store.name} />
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  )
}
