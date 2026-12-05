import { ArrowDownLeft, HandCoins, ReceiptText, Undo2, Wallet } from 'lucide-react'
import { useState } from 'react'
import { Input, Spinner, StatCard, Table, TBody, TD, TH, THead, TR } from '@/components/ui'
import { cn } from '@/lib/cn'
import { errorMessage } from '@/lib/errors'
import { formatMoney } from '@/lib/money'
import { useDailyReport, type Scope } from '../api'
import { Money, ReportError, ReportSection, StatementLine } from '../components/ReportBits'
import { isoDate } from '../ranges'

export function DailyTab({ scope }: { scope: Scope }) {
  const today = isoDate(new Date())
  const [date, setDate] = useState(today)
  const report = useDailyReport(scope, date)
  const r = report.data

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end gap-3">
        <Input
          type="date"
          label="Day"
          value={date}
          max={today}
          onChange={(e) => e.target.value && setDate(e.target.value)}
          className="w-48"
        />
        {r && (
          <p className="pb-2 text-sm text-muted">
            {new Date(`${r.date}T00:00:00`).toLocaleDateString('en-PK', { dateStyle: 'full' })} ·{' '}
            {r.scope === 'all' ? 'All branches' : r.branches[0]?.name}
          </p>
        )}
      </div>

      {report.isPending ? (
        <Spinner />
      ) : !r ? (
        <ReportError message={errorMessage(report.error)} />
      ) : (
        <div className={cn('space-y-5 transition-opacity', report.isPlaceholderData && 'opacity-60')}>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <StatCard
              label="Sales"
              value={formatMoney(r.summary.sales)}
              icon={<ReceiptText className="size-4" />}
              hint={`${r.summary.bills} bill${r.summary.bills === 1 ? '' : 's'}${r.summary.voided_count ? ` · ${r.summary.voided_count} voided` : ''}`}
            />
            <StatCard
              label="Returns"
              value={formatMoney(r.summary.returns)}
              icon={<Undo2 className="size-4" />}
              hint={`Net sales ${formatMoney(r.summary.net_sales)}`}
            />
            <StatCard
              label="New udhaar"
              value={formatMoney(r.summary.udhaar_given)}
              icon={<HandCoins className="size-4" />}
              hint="Left unpaid on this day's bills"
            />
            <StatCard
              label="Udhaar recovered"
              value={formatMoney(r.summary.udhaar_recovered)}
              icon={<ArrowDownLeft className="size-4" />}
              hint="Money in, not a sale"
            />
            <StatCard
              className="col-span-2 lg:col-span-1"
              label="Money in"
              value={formatMoney(r.summary.money_in)}
              icon={<Wallet className="size-4" />}
              hint="No vouchers or exchange"
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-5">
            <ReportSection title="Cash in drawer" className="lg:col-span-2">
              <div className="divide-y divide-line">
                <StatementLine label="Cash taken at billing" value={r.cash.at_billing} sign="+" />
                <StatementLine label="Udhaar recovered in cash" value={r.cash.recovered} sign="+" />
                <StatementLine label="Change given back" value={r.cash.change_given} sign="−" />
                <StatementLine label="Cash refunds (returns)" value={r.cash.refunds} sign="−" />
                <StatementLine
                  label="Should be in the drawer"
                  value={r.cash.expected}
                  sign="="
                  total
                  hint="Plus the opening cash. Expenses come in Phase 2."
                />
              </div>
            </ReportSection>

            <ReportSection title="By payment method" className="lg:col-span-3">
              <Table>
                <THead>
                  <tr>
                    <TH>Method</TH>
                    <TH className="text-right">Billing</TH>
                    <TH className="hidden text-right sm:table-cell">Recovered</TH>
                    <TH className="text-right">Out</TH>
                    <TH className="text-right">Net</TH>
                  </tr>
                </THead>
                <TBody>
                  {r.methods.map((m) => (
                    <TR key={m.method}>
                      <TD className="font-semibold">{m.label}</TD>
                      <TD className="text-right">
                        <Money value={m.at_billing} />
                      </TD>
                      <TD className="hidden text-right sm:table-cell">
                        <Money value={m.recovered} />
                      </TD>
                      <TD className="text-right text-muted">
                        {Number(m.change) + Number(m.refunds) > 0 ? (
                          <span title={`Change ${formatMoney(m.change)}, refunds ${formatMoney(m.refunds)}`}>
                            −{formatMoney(String(Number(m.change) + Number(m.refunds)))}
                          </span>
                        ) : (
                          '—'
                        )}
                      </TD>
                      <TD className="text-right">
                        <Money value={m.net} strong />
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
              <p className="text-xs text-muted">
                Out = change given (cash) and refunds paid back. Vouchers and exchange credit are not new
                money.
              </p>
            </ReportSection>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <ReportSection title="By account">
              {r.accounts.length === 0 ? (
                <p className="text-sm text-muted">
                  No money came to a bank, JazzCash, EasyPaisa or card account.
                </p>
              ) : (
                <Table>
                  <THead>
                    <tr>
                      <TH>Account</TH>
                      <TH className="text-right">In</TH>
                      <TH className="text-right">Refunds</TH>
                      <TH className="text-right">Net</TH>
                    </tr>
                  </THead>
                  <TBody>
                    {r.accounts.map((a) => (
                      <TR key={a.account}>
                        <TD className="font-semibold">{a.name}</TD>
                        <TD className="text-right">
                          <Money value={String(Number(a.at_billing) + Number(a.recovered))} />
                        </TD>
                        <TD className="text-right">
                          <Money value={a.refunds} />
                        </TD>
                        <TD className="text-right">
                          <Money value={a.net} strong />
                        </TD>
                      </TR>
                    ))}
                  </TBody>
                </Table>
              )}
            </ReportSection>

            <ReportSection title="By cashier">
              {r.cashiers.length === 0 ? (
                <p className="text-sm text-muted">No bills on this day.</p>
              ) : (
                <Table>
                  <THead>
                    <tr>
                      <TH>Cashier</TH>
                      <TH className="text-right">Bills</TH>
                      <TH className="text-right">Sales</TH>
                      <TH className="text-right">Cash in</TH>
                    </tr>
                  </THead>
                  <TBody>
                    {r.cashiers.map((c) => (
                      <TR key={c.cashier}>
                        <TD className="font-semibold">{c.name}</TD>
                        <TD className="num text-right">{c.bills}</TD>
                        <TD className="text-right">
                          <Money value={c.sales} />
                        </TD>
                        <TD className="text-right">
                          <Money value={c.cash_in} strong />
                        </TD>
                      </TR>
                    ))}
                  </TBody>
                </Table>
              )}
            </ReportSection>
          </div>

          <ReportSection title="Other">
            <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-3 lg:grid-cols-6">
              {[
                ['Promotion discounts', r.discounts.promotion],
                ['Manual discounts', r.discounts.manual],
                ['Tax on bills', r.discounts.tax],
                ['Vouchers given', r.vouchers.issued],
                ['Vouchers spent', r.vouchers.spent],
                ['Exchange credit used', r.exchange_credit],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt className="text-muted">{label}</dt>
                  <dd className="font-semibold">
                    <Money value={value} />
                  </dd>
                </div>
              ))}
            </dl>
          </ReportSection>
        </div>
      )}
    </div>
  )
}
