import {
  AlarmClock,
  ArrowDownLeft,
  HandCoins,
  Layers,
  MessageCircle,
  ReceiptText,
  ScanBarcode,
  TrendingUp,
  Undo2,
  Users,
  Wallet,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { FabricRollIcon, ShirtFoldIcon } from '@/components/icons/ClothingIcons'
import { Button, Card, EmptyState, Spinner, StatCard } from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { CategoryBars, SalesBarChart } from '@/features/reports/components/BarChart'
import { Toggle } from '@/features/reports/components/Toggle'
import { changeText, daysLate, reminderText } from '@/features/reports/dashboard'
import { useDashboard } from '@/features/reports/api'
import { waLink } from '@/features/sales/whatsapp'
import { usePaymentAccounts } from '@/features/settings/api'
import { cn } from '@/lib/cn'
import { errorMessage } from '@/lib/errors'
import { formatMoney } from '@/lib/money'
import { roleAtLeast, type Dashboard, type Me } from '@/lib/types'

function greeting(): string {
  const h = new Date().getHours()
  if (h < 12) return 'Good morning'
  if (h < 17) return 'Good afternoon'
  return 'Good evening'
}

/** Cashiers only bill; reports are for managers and the owner. */
function CashierHome({ me }: { me: Me }) {
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <p className="text-sm font-semibold text-accent-text">{greeting()}</p>
        <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">{me.full_name || me.username}</h1>
      </div>
      <div className="tape-divider" />
      <EmptyState
        icon={<FabricRollIcon size={34} />}
        title="Ready to bill"
        description="Scan an item or search by name to start a bill."
        action={
          <Button asChild variant="accent">
            <Link to="/pos">
              <ScanBarcode className="size-5" aria-hidden /> Open billing
            </Link>
          </Button>
        }
      />
    </div>
  )
}

function DueList({ data, storeName }: { data: Dashboard; storeName: string }) {
  const accounts = usePaymentAccounts()
  const { due } = data
  return (
    <Card className="space-y-4 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold">
            <AlarmClock className="size-5 text-accent-text" aria-hidden /> Udhaar due
          </h2>
          <p className="mt-1 text-sm text-muted">
            Today: <span className="num font-semibold text-text">{due.today_count}</span> ·{' '}
            <span className="num">{formatMoney(due.today_amount)}</span>
            <span className="mx-2">|</span>
            Late: <span className="num font-semibold text-maroon dark:text-red-300">
              {due.overdue_count}
            </span>{' '}
            · <span className="num">{formatMoney(due.overdue_amount)}</span>
          </p>
        </div>
        <Button asChild variant="secondary" size="sm">
          <Link to="/customers">All udhaar</Link>
        </Button>
      </div>
      {due.bills.length === 0 ? (
        <p className="rounded-xl bg-fern-light px-4 py-3 text-sm font-semibold text-fern dark:bg-fern/20 dark:text-emerald-200">
          Nothing due today. All udhaar is on time.
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {due.bills.map((bill) => {
            const late = daysLate(bill.due_date, data.date)
            const text = reminderText(bill, storeName, accounts.data ?? [], data.date)
            return (
              <li key={bill.id} className="flex items-center gap-2 py-3 sm:gap-3">
                <div className="min-w-0 flex-1">
                  <Link to={`/sales/${bill.id}`} className="font-semibold hover:underline">
                    {bill.customer_name || 'Customer'}
                  </Link>
                  <p className="truncate text-xs text-muted">
                    {bill.number} · {bill.customer_phone}
                  </p>
                </div>
                <span
                  className={cn(
                    'rounded-full px-2.5 py-0.5 text-xs font-bold',
                    late > 0
                      ? 'bg-maroon-light text-maroon dark:bg-maroon/30 dark:text-red-200'
                      : 'bg-thread-light text-thread-dark dark:bg-thread/20 dark:text-thread',
                  )}
                >
                  {late > 0 ? `${late} day${late === 1 ? '' : 's'} late` : 'Due today'}
                </span>
                <span className="num text-right font-bold sm:w-28">{formatMoney(bill.balance_due)}</span>
                <Button
                  asChild
                  variant="ghost"
                  size="sm"
                  aria-label={`Send WhatsApp reminder to ${bill.customer_name}`}
                >
                  <a href={waLink(text, bill.customer_phone)} target="_blank" rel="noreferrer">
                    <MessageCircle className="size-4 text-fern" aria-hidden />
                    <span className="hidden sm:inline">Remind</span>
                  </a>
                </Button>
              </li>
            )
          })}
        </ul>
      )}
      {due.today_count + due.overdue_count > due.bills.length && (
        <p className="text-xs text-muted">
          Showing the oldest {due.bills.length}. See all in{' '}
          <Link to="/customers" className="underline">
            Udhaar
          </Link>
          .
        </p>
      )}
    </Card>
  )
}

function ManagerDashboard({ me }: { me: Me }) {
  const [scope, setScope] = useState<'branch' | 'all'>('branch')
  const [days, setDays] = useState<7 | 30>(7)
  const dash = useDashboard(scope, days)
  const manyBranches = me.branches.length > 1

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-accent-text">
            {greeting()}, {me.first_name || me.username}
          </p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Your store today</h1>
          {dash.data && (
            <p className="mt-1 text-sm text-muted">
              {new Date(`${dash.data.date}T00:00:00`).toLocaleDateString('en-PK', { dateStyle: 'full' })} ·{' '}
              {dash.data.scope === 'all' ? 'All branches' : dash.data.branches[0]?.name}
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {manyBranches && (
            <Toggle
              label="Branches"
              value={scope}
              onChange={setScope}
              options={[
                { value: 'branch', label: 'This branch' },
                { value: 'all', label: 'All branches' },
              ]}
            />
          )}
          <Button asChild variant="accent">
            <Link to="/pos">
              <ScanBarcode className="size-4" aria-hidden /> New bill
            </Link>
          </Button>
        </div>
      </div>
      <div className="tape-divider" />

      {dash.isPending ? (
        <Spinner />
      ) : dash.error ? (
        <p role="alert" className="rounded-xl bg-maroon-light px-4 py-3 text-sm font-semibold text-maroon">
          {errorMessage(dash.error)}
        </p>
      ) : (
        <div className={cn('space-y-6 transition-opacity', dash.isPlaceholderData && 'opacity-60')}>
          <Card className="dark:bg-ink-800 relative overflow-hidden bg-ink p-5 text-linen sm:p-6">
            <ShirtFoldIcon
              size={140}
              className="pointer-events-none absolute -right-6 -bottom-8 text-thread/15"
              aria-hidden
            />
            <p className="text-sm font-semibold text-thread">Today&apos;s sales</p>
            <p className="num mt-1 text-4xl font-extrabold tracking-tight sm:text-5xl">
              {formatMoney(dash.data.today.sales)}
            </p>
            <p className="mt-2 text-sm text-linen/75">
              {dash.data.today.bills} bill{dash.data.today.bills === 1 ? '' : 's'}
              {changeText(dash.data.today.sales, dash.data.yesterday.sales) &&
                ` · ${changeText(dash.data.today.sales, dash.data.yesterday.sales)}`}
              {dash.data.today.voided_count > 0 && ` · ${dash.data.today.voided_count} voided (not counted)`}
            </p>
          </Card>

          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard
              label="Returns"
              value={formatMoney(dash.data.today.returns)}
              icon={<Undo2 className="size-4" />}
              hint={`${dash.data.today.returns_count} return${dash.data.today.returns_count === 1 ? '' : 's'} · net ${formatMoney(dash.data.today.net_sales)}`}
            />
            <StatCard
              label="Udhaar given"
              value={formatMoney(dash.data.today.udhaar_given)}
              icon={<HandCoins className="size-4" />}
              tone={Number(dash.data.today.udhaar_given) > 0 ? 'bad' : 'default'}
              hint="Left unpaid on today's bills"
            />
            <StatCard
              label="Udhaar recovered"
              value={formatMoney(dash.data.today.udhaar_recovered)}
              icon={<ArrowDownLeft className="size-4" />}
              tone={Number(dash.data.today.udhaar_recovered) > 0 ? 'good' : 'default'}
              hint="Money in, not a sale"
            />
            <StatCard
              label="Money in"
              value={formatMoney(dash.data.today.money_in)}
              icon={<Wallet className="size-4" />}
              hint="Billing + recovered (no vouchers)"
            />
            <StatCard
              label="Market udhaar"
              value={formatMoney(dash.data.market_udhaar.amount)}
              icon={<Users className="size-4" />}
              hint={`${dash.data.market_udhaar.customers} customer${dash.data.market_udhaar.customers === 1 ? '' : 's'} owe (whole store)`}
            />
            <Link
              to="/stock"
              className="rounded-(--radius-card) focus-visible:ring-4 focus-visible:ring-thread/30"
            >
              <StatCard
                className="h-full"
                label="Low stock"
                value={String(dash.data.low_stock)}
                icon={<Layers className="size-4" />}
                tone={dash.data.low_stock > 0 ? 'bad' : 'default'}
                hint="Items at or below their level"
              />
            </Link>
            <Link
              to="/sales"
              className={cn(
                'rounded-(--radius-card) focus-visible:ring-4 focus-visible:ring-thread/30',
                !dash.data.profit && 'col-span-2',
              )}
            >
              <StatCard
                className="h-full"
                label="Received at billing"
                value={formatMoney(dash.data.today.received_at_billing)}
                icon={<ReceiptText className="size-4" />}
                hint="All payment methods on today's bills"
              />
            </Link>
            {dash.data.profit && (
              <Link
                to="/reports?tab=profit"
                className="rounded-(--radius-card) focus-visible:ring-4 focus-visible:ring-thread/30"
              >
                <StatCard
                  className="h-full"
                  label="Today's gross profit"
                  value={formatMoney(dash.data.profit.gross_profit)}
                  icon={<TrendingUp className="size-4" />}
                  tone={Number(dash.data.profit.gross_profit) < 0 ? 'bad' : 'good'}
                  hint={
                    dash.data.profit.missing_cost_lines > 0
                      ? `${dash.data.profit.missing_cost_lines} line(s) without cost`
                      : dash.data.profit.margin
                        ? `${dash.data.profit.margin}% margin · owner only`
                        : 'Owner only'
                  }
                />
              </Link>
            )}
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="space-y-4 p-5 lg:col-span-2">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-bold">Sales, last {days} days</h2>
                <Toggle
                  label="Days"
                  value={days}
                  onChange={setDays}
                  options={[
                    { value: 7, label: '7 days' },
                    { value: 30, label: '30 days' },
                  ]}
                />
              </div>
              <SalesBarChart rows={dash.data.series} />
            </Card>
            <Card className="space-y-4 p-5">
              <h2 className="text-lg font-bold">Top categories</h2>
              {dash.data.top_categories.length === 0 ? (
                <p className="text-sm text-muted">No sales in the last {days} days.</p>
              ) : (
                <CategoryBars rows={dash.data.top_categories} />
              )}
            </Card>
          </div>

          <DueList data={dash.data} storeName={me.store.name} />
        </div>
      )}
    </div>
  )
}

export default function DashboardPage() {
  const me = useCurrentUser()
  return roleAtLeast(me.role, 'manager') ? <ManagerDashboard me={me} /> : <CashierHome me={me} />
}
