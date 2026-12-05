import { useState } from 'react'
import { Link } from 'react-router'
import { Select, Spinner, Table, TBody, TD, TH, THead, TR } from '@/components/ui'
import { cn } from '@/lib/cn'
import { errorMessage } from '@/lib/errors'
import { formatMoney } from '@/lib/money'
import { useAdjustmentsReport, useVoidedReport, type Range, type Scope } from '../api'
import { RangePicker } from '../components/RangePicker'
import { Money, ReportError, ReportSection } from '../components/ReportBits'
import { presetRange } from '../ranges'

const REASONS = [
  { value: '', label: 'All reasons' },
  { value: 'damaged', label: 'Damaged' },
  { value: 'lost', label: 'Lost / theft' },
  { value: 'cut_piece_waste', label: 'Cut piece waste' },
  { value: 'gift_personal', label: 'Gift / personal use' },
  { value: 'count_correction', label: 'Count correction' },
  { value: 'found_extra', label: 'Found extra' },
]
const REASON_LABEL = Object.fromEntries(REASONS.map((r) => [r.value, r.label]))

const when = (iso: string) =>
  new Date(iso).toLocaleString('en-PK', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })

function VoidedSection({ scope, range }: { scope: Scope; range: Range }) {
  const report = useVoidedReport(scope, range)
  const r = report.data
  return (
    <ReportSection
      title="Voided bills"
      action={
        r && (
          <p className="text-sm text-muted">
            <span className="num font-semibold text-text">{r.total.count}</span> bill
            {r.total.count === 1 ? '' : 's'} · <span className="num">{formatMoney(r.total.amount)}</span>
          </p>
        )
      }
    >
      {report.isPending ? (
        <Spinner />
      ) : !r ? (
        <ReportError message={errorMessage(report.error)} />
      ) : r.bills.length === 0 ? (
        <p className="text-sm text-muted">No bill was voided in this period.</p>
      ) : (
        <div className={cn('space-y-3', report.isPlaceholderData && 'opacity-60')}>
          {r.by_user.length > 0 && (
            <p className="text-sm text-muted">
              Voided by:{' '}
              {r.by_user.map((u) => `${u.name} (${u.count}, ${formatMoney(u.amount)})`).join(' · ')}
            </p>
          )}
          <Table>
            <THead>
              <tr>
                <TH>Bill</TH>
                <TH className="hidden md:table-cell">Billed by</TH>
                <TH>Voided</TH>
                <TH>Reason</TH>
                <TH className="text-right">Total</TH>
              </tr>
            </THead>
            <TBody>
              {r.bills.map((b) => (
                <TR key={b.id}>
                  <TD>
                    <Link to={`/sales/${b.id}`} className="font-mono text-xs font-semibold hover:underline">
                      {b.number}
                    </Link>
                    <p className="text-xs text-muted">{when(b.created_at)}</p>
                  </TD>
                  <TD className="hidden md:table-cell">{b.cashier_name}</TD>
                  <TD>
                    <p>{b.voided_by_name}</p>
                    <p className="text-xs text-muted">
                      {b.minutes_after !== null && b.minutes_after > 0
                        ? `${b.minutes_after} min later`
                        : 'At once'}
                    </p>
                  </TD>
                  <TD className="max-w-56 text-sm">{b.void_reason}</TD>
                  <TD className="text-right">
                    <Money value={b.total} strong />
                  </TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      )}
    </ReportSection>
  )
}

function AdjustmentsSection({ scope, range }: { scope: Scope; range: Range }) {
  const [reason, setReason] = useState('')
  const report = useAdjustmentsReport(scope, range, reason)
  const r = report.data
  return (
    <ReportSection
      title="Stock adjustments"
      action={
        <Select
          aria-label="Reason"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          options={REASONS}
          className="w-52"
        />
      }
    >
      {report.isPending ? (
        <Spinner />
      ) : !r ? (
        <ReportError message={errorMessage(report.error)} />
      ) : (
        <div className={cn('space-y-3', report.isPlaceholderData && 'opacity-60')}>
          <div className="flex flex-wrap gap-2">
            {r.by_reason.map((row) => (
              <span key={row.reason} className="rounded-full bg-surface-2 px-3 py-1 text-xs font-semibold">
                {row.label}: {row.count} · <Money value={row.value} />
              </span>
            ))}
            {r.total.missing_cost > 0 && (
              <span className="rounded-full bg-thread-light px-3 py-1 text-xs font-semibold text-thread-dark">
                {r.total.missing_cost} without cost
              </span>
            )}
          </div>
          {r.rows.length === 0 ? (
            <p className="text-sm text-muted">No stock adjustments in this period.</p>
          ) : (
            <Table>
              <THead>
                <tr>
                  <TH>When</TH>
                  <TH>Item</TH>
                  <TH>Reason</TH>
                  <TH className="text-right">Qty</TH>
                  <TH className="text-right">Value</TH>
                </tr>
              </THead>
              <TBody>
                {r.rows.map((m) => (
                  <TR key={m.id}>
                    <TD className="text-sm whitespace-nowrap">
                      {when(m.created_at)}
                      <p className="text-xs text-muted">{m.user_name}</p>
                    </TD>
                    <TD>
                      <p className="font-semibold">{m.product_name}</p>
                      <p className="text-xs text-muted">
                        {[m.size, m.color].filter(Boolean).join(' / ')} ·{' '}
                        <span className="font-mono">{m.sku}</span>
                      </p>
                    </TD>
                    <TD className="text-sm">
                      {REASON_LABEL[m.reason] ?? m.reason}
                      {m.note && <p className="text-xs text-muted">{m.note}</p>}
                    </TD>
                    <TD
                      className={cn(
                        'num text-right font-semibold',
                        Number(m.quantity) < 0 ? 'text-maroon dark:text-red-300' : 'text-fern',
                      )}
                    >
                      {Number(m.quantity) > 0 ? '+' : ''}
                      {Number(m.quantity).toLocaleString('en-PK', { maximumFractionDigits: 3 })} {m.unit}
                    </TD>
                    <TD className="text-right">
                      <Money value={m.value} />
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          )}
        </div>
      )}
    </ReportSection>
  )
}

export function ControlTab({ scope }: { scope: Scope }) {
  const [range, setRange] = useState<Range>(presetRange('month'))
  return (
    <div className="space-y-5">
      <RangePicker value={range} onChange={setRange} />
      <VoidedSection scope={scope} range={range} />
      <AdjustmentsSection scope={scope} range={range} />
    </div>
  )
}
