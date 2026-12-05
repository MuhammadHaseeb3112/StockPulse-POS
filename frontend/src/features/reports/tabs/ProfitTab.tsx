import { AlertTriangle } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { Select, Spinner, StatCard, Table, TBody, TD, TH, THead, TR } from '@/components/ui'
import { cn } from '@/lib/cn'
import { errorMessage } from '@/lib/errors'
import { formatMoney } from '@/lib/money'
import type { ProfitGroup } from '@/lib/types'
import { useProfitReport, type Range, type Scope } from '../api'
import { RangePicker } from '../components/RangePicker'
import { Money, ReportError, ReportSection, StatementLine } from '../components/ReportBits'
import { presetRange } from '../ranges'

const GROUPS: { value: ProfitGroup | ''; label: string }[] = [
  { value: '', label: 'No breakdown' },
  { value: 'day', label: 'By day' },
  { value: 'month', label: 'By month' },
  { value: 'branch', label: 'By branch' },
  { value: 'category', label: 'By category' },
  { value: 'brand', label: 'By brand' },
  { value: 'product', label: 'By product' },
  { value: 'cashier', label: 'By cashier' },
  { value: 'promotion', label: 'By promotion' },
]

export function ProfitTab({ scope }: { scope: Scope }) {
  const [range, setRange] = useState<Range>(presetRange('month'))
  const [group, setGroup] = useState<ProfitGroup | ''>('category')
  const report = useProfitReport(scope, range, group)
  const r = report.data

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <RangePicker value={range} onChange={setRange} />
        <Select
          label="Breakdown"
          value={group}
          onChange={(e) => setGroup(e.target.value as ProfitGroup | '')}
          options={GROUPS}
          className="w-48"
        />
      </div>

      {report.isPending ? (
        <Spinner />
      ) : !r ? (
        <ReportError message={errorMessage(report.error)} />
      ) : (
        <div className={cn('space-y-5 transition-opacity', report.isPlaceholderData && 'opacity-60')}>
          {r.total.missing_cost_lines > 0 && (
            <div
              role="status"
              className="flex items-start gap-3 rounded-2xl border border-thread bg-thread-light p-4 text-sm dark:bg-thread/15"
            >
              <AlertTriangle
                className="mt-0.5 size-5 shrink-0 text-thread-dark dark:text-thread"
                aria-hidden
              />
              <p>
                <span className="font-bold">
                  {r.total.missing_cost_lines} sold line{r.total.missing_cost_lines === 1 ? '' : 's'} have no
                  cost price
                </span>{' '}
                ({formatMoney(r.total.missing_cost_sales)} of sales). They are left out of profit, so profit
                is incomplete.{' '}
                <Link to="/products" className="font-semibold underline">
                  Add cost prices
                </Link>
                .
              </p>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard
              label="Net sales"
              value={formatMoney(r.total.net_sales)}
              hint={`Sales ${formatMoney(r.total.sales)} − returns`}
            />
            <StatCard
              label="Gross profit"
              value={formatMoney(r.total.gross_profit)}
              tone={Number(r.total.gross_profit) < 0 ? 'bad' : 'good'}
              hint={r.total.margin ? `${r.total.margin}% margin` : 'No costed sales'}
            />
            <StatCard
              label="Stock loss"
              value={formatMoney(r.total.stock_loss)}
              tone={Number(r.total.stock_loss) > 0 ? 'bad' : 'default'}
              hint="Damaged, lost, waste, gifts at cost"
            />
            <StatCard
              label="Net profit"
              value={formatMoney(r.total.net_profit)}
              tone={Number(r.total.net_profit) < 0 ? 'bad' : 'good'}
              hint="Expenses come in Phase 2"
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-5">
            <ReportSection title="Profit" className="lg:col-span-2">
              <div className="divide-y divide-line">
                <StatementLine label="Sales" value={r.total.sales} />
                <StatementLine label="Returns" value={r.total.returns} sign="−" />
                <StatementLine label="Net sales" value={r.total.net_sales} sign="=" />
                <StatementLine label="Tax collected" value={r.total.tax} sign="−" />
                {Number(r.total.missing_cost_sales) > 0 && (
                  <StatementLine
                    label="Sales without cost"
                    value={r.total.missing_cost_sales}
                    sign="−"
                    hint="Not in profit"
                  />
                )}
                <StatementLine label="Cost of goods sold" value={r.total.cogs} sign="−" />
                <StatementLine label="Gross profit" value={r.total.gross_profit} sign="=" total />
                <StatementLine label="Stock loss" value={r.total.stock_loss} sign="−" />
                <StatementLine label="Net profit" value={r.total.net_profit} sign="=" total />
              </div>
            </ReportSection>

            <ReportSection title="Stock loss" className="lg:col-span-3">
              {Number(r.total.stock_loss) === 0 && r.stock_loss.by_reason.length === 0 ? (
                <p className="text-sm text-muted">No stock was lost in this period.</p>
              ) : (
                <div className="divide-y divide-line">
                  {r.stock_loss.by_reason.map((row) => (
                    <StatementLine key={row.reason} label={row.label} value={row.amount} />
                  ))}
                  <StatementLine label="Damaged returns" value={r.stock_loss.damaged_returns} />
                </div>
              )}
              <p className="text-xs text-muted">
                Count corrections at cost: {formatMoney(r.stock_loss.count_difference)} (+ found extra, −
                missing; not in the loss line).
                {r.stock_loss.missing_cost_moves > 0 &&
                  ` ${r.stock_loss.missing_cost_moves} adjustment(s) had no cost and are not counted.`}
              </p>
            </ReportSection>
          </div>

          {group && (
            <ReportSection title={GROUPS.find((g) => g.value === group)?.label ?? 'Breakdown'}>
              {r.rows.length === 0 ? (
                <p className="text-sm text-muted">No sales in this period.</p>
              ) : (
                <Table>
                  <THead>
                    <tr>
                      <TH>{group === 'day' ? 'Day' : group === 'month' ? 'Month' : 'Name'}</TH>
                      <TH className="text-right">Net sales</TH>
                      <TH className="hidden text-right sm:table-cell">Cost</TH>
                      <TH className="text-right">Gross profit</TH>
                      <TH className="hidden text-right sm:table-cell">Margin</TH>
                    </tr>
                  </THead>
                  <TBody>
                    {r.rows.map((row) => (
                      <TR key={row.key || row.label}>
                        <TD className="font-semibold">
                          {row.label}
                          {row.missing_cost_lines > 0 && (
                            <span
                              className="ml-2 text-xs font-normal text-thread-dark dark:text-thread"
                              title="Lines without cost"
                            >
                              ⚠ {row.missing_cost_lines}
                            </span>
                          )}
                        </TD>
                        <TD className="text-right">
                          <Money value={row.net_sales} />
                        </TD>
                        <TD className="hidden text-right sm:table-cell">
                          <Money value={row.cogs} />
                        </TD>
                        <TD className="text-right">
                          <Money value={row.gross_profit} strong />
                        </TD>
                        <TD className="num hidden text-right text-muted sm:table-cell">
                          {row.margin ? `${row.margin}%` : '—'}
                        </TD>
                      </TR>
                    ))}
                  </TBody>
                </Table>
              )}
            </ReportSection>
          )}
        </div>
      )}
    </div>
  )
}
