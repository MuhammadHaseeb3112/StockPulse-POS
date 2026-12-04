import { formatMoney, formatQty } from '@/lib/money'
import { METHOD_LABELS, type Sale, type Store } from '@/lib/types'

export type PaperSize = 'a4' | 'a5'

function when(value: string) {
  return new Date(value).toLocaleString('en-PK', { dateStyle: 'medium', timeStyle: 'short' })
}

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={strong ? 'flex justify-between font-bold' : 'flex justify-between'}>
      <span>{label}</span>
      <span className="tabular-nums">{value}</span>
    </div>
  )
}

/** The printed bill (A4/A5). Black on white, simple fonts, works on any printer. Never shows cost. */
export function BillDocument({ sale, store }: { sale: Sale; store: Store }) {
  const variant = (i: Sale['items'][number]) => [i.size, i.color].filter(Boolean).join(' / ')
  return (
    <div
      className="relative bg-white text-black"
      style={{ fontFamily: 'Arial, Helvetica, sans-serif', fontSize: '10pt' }}
    >
      {sale.status === 'voided' && (
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 grid place-items-center text-[64pt] font-black text-black/10"
          style={{ transform: 'rotate(-24deg)' }}
        >
          VOIDED
        </div>
      )}
      <header className="border-b-2 border-black pb-2 text-center">
        <p className="text-[16pt] font-bold uppercase">{store.name}</p>
        {store.address && <p>{store.address}</p>}
        <p>
          {[store.phone && `Phone ${store.phone}`, store.ntn && `NTN ${store.ntn}`]
            .filter(Boolean)
            .join(' · ')}
        </p>
        {store.receipt_header && <p className="mt-1 whitespace-pre-line">{store.receipt_header}</p>}
      </header>

      <section className="mt-2 flex flex-wrap justify-between gap-2">
        <div>
          <p className="text-[12pt] font-bold">Bill {sale.number}</p>
          <p>{when(sale.created_at)}</p>
          <p>
            {sale.branch_name} · {sale.cashier_name}
          </p>
        </div>
        {(sale.customer_name || sale.customer_phone) && (
          <div className="text-right">
            <p className="font-bold">{sale.customer_name}</p>
            <p>{sale.customer_phone}</p>
          </div>
        )}
      </section>

      <table className="mt-3 w-full border-collapse">
        <thead>
          <tr className="border-y border-black text-left">
            <th className="py-1 pr-2">#</th>
            <th className="py-1 pr-2">Item</th>
            <th className="py-1 pr-2 text-right">Qty</th>
            <th className="py-1 pr-2 text-right">Price</th>
            <th className="py-1 pr-2 text-right">Disc.</th>
            <th className="py-1 text-right">Total</th>
          </tr>
        </thead>
        <tbody>
          {sale.items.map((item, i) => {
            const discount = Number(item.manual_discount) + Number(item.promotion_discount)
            return (
              <tr key={item.id} className="border-b border-black/20 align-top">
                <td className="py-1 pr-2">{i + 1}</td>
                <td className="py-1 pr-2">
                  {item.product_name}
                  <span className="block text-[8.5pt]">
                    {[item.article_no, variant(item)].filter(Boolean).join(' · ')}
                    {item.promotion_name && ` · ${item.promotion_name}`}
                  </span>
                </td>
                <td className="py-1 pr-2 text-right tabular-nums">
                  {formatQty(item.quantity, item.unit_short)}
                </td>
                <td className="py-1 pr-2 text-right tabular-nums">
                  {formatMoney(item.list_price, { currency: '' })}
                </td>
                <td className="py-1 pr-2 text-right tabular-nums">
                  {discount > 0 ? formatMoney(discount.toFixed(2), { currency: '' }) : ''}
                </td>
                <td className="py-1 text-right tabular-nums">
                  {formatMoney(item.line_total, { currency: '' })}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>

      <section className="mt-2 ml-auto w-full max-w-[70mm] space-y-0.5">
        <Row label="Subtotal" value={formatMoney(sale.subtotal)} />
        {Number(sale.discount_total) > 0 && (
          <Row label="Discount" value={`− ${formatMoney(sale.discount_total)}`} />
        )}
        {Number(sale.tax_total) > 0 && <Row label="Sales tax" value={formatMoney(sale.tax_total)} />}
        <div className="border-t border-black pt-0.5 text-[12pt]">
          <Row label="Total" value={formatMoney(sale.total)} strong />
        </div>
        {sale.payments.map((p) => (
          <Row
            key={p.id}
            label={`${METHOD_LABELS[p.method]}${p.account_name ? ` (${p.account_name})` : ''}`}
            value={formatMoney(p.amount)}
          />
        ))}
        {Number(sale.change_given) > 0 && (
          <Row label="Change (cash)" value={formatMoney(sale.change_given)} />
        )}
        {sale.later_payments.map((p) => (
          <Row key={p.number} label={`Paid later ${p.number}`} value={formatMoney(p.amount)} />
        ))}
        {sale.returns.map((r) => (
          <Row key={r.number} label={`Returned ${r.number}`} value={`− ${formatMoney(r.refund_total)}`} />
        ))}
        {Number(sale.balance_due) > 0 && (
          <div className="border-t border-black pt-0.5">
            <Row label="Udhaar left" value={formatMoney(sale.balance_due)} strong />
            {sale.due_date && <Row label="Due date" value={sale.due_date} />}
          </div>
        )}
      </section>

      {sale.status === 'voided' && (
        <p className="mt-2 font-bold">
          Voided {sale.voided_at ? when(sale.voided_at) : ''} by {sale.voided_by_name}: {sale.void_reason}
        </p>
      )}
      {sale.note && <p className="mt-2">Note: {sale.note}</p>}
      <footer className="mt-4 border-t border-black pt-2 text-center text-[9pt]">
        {store.receipt_footer ? (
          <p className="whitespace-pre-line">{store.receipt_footer}</p>
        ) : (
          <p>Thank you!</p>
        )}
      </footer>
    </div>
  )
}
