import { formatMoney, formatQty } from '@/lib/money'
import type { SaleReturn, Store } from '@/lib/types'

const METHOD: Record<string, string> = {
  cash: 'Cash',
  account: 'To account',
  voucher: 'Store credit voucher',
}

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={strong ? 'flex justify-between font-bold' : 'flex justify-between'}>
      <span>{label}</span>
      <span className="tabular-nums">{value}</span>
    </div>
  )
}

/** Printed return slip. Black on white for any printer. */
export function ReturnDocument({ ret, store }: { ret: SaleReturn; store: Store }) {
  return (
    <div
      className="bg-white text-black"
      style={{ fontFamily: 'Arial, Helvetica, sans-serif', fontSize: '10pt' }}
    >
      <header className="border-b-2 border-black pb-2 text-center">
        <p className="text-[16pt] font-bold uppercase">{store.name}</p>
        {store.address && <p>{store.address}</p>}
        {store.phone && <p>Phone {store.phone}</p>}
      </header>
      <section className="mt-2 flex flex-wrap justify-between gap-2">
        <div>
          <p className="text-[12pt] font-bold">Return slip {ret.number}</p>
          <p>
            {new Date(ret.created_at).toLocaleString('en-PK', { dateStyle: 'medium', timeStyle: 'short' })}
          </p>
          <p>
            For bill {ret.sale_number} · {ret.branch_name} · {ret.user_name}
          </p>
        </div>
        {(ret.customer_name || ret.customer_phone) && (
          <div className="text-right">
            <p className="font-bold">{ret.customer_name}</p>
            <p>{ret.customer_phone}</p>
          </div>
        )}
      </section>
      <table className="mt-3 w-full border-collapse">
        <thead>
          <tr className="border-y border-black text-left">
            <th className="py-1 pr-2">Item</th>
            <th className="py-1 pr-2 text-right">Qty</th>
            <th className="py-1 pr-2">Condition</th>
            <th className="py-1 text-right">Refund</th>
          </tr>
        </thead>
        <tbody>
          {ret.items.map((item) => (
            <tr key={item.id} className="border-b border-black/20 align-top">
              <td className="py-1 pr-2">
                {item.product_name}
                <span className="block text-[8.5pt]">
                  {[item.size, item.color, item.sku].filter(Boolean).join(' · ')}
                </span>
              </td>
              <td className="py-1 pr-2 text-right tabular-nums">
                {formatQty(item.quantity, item.unit_short)}
              </td>
              <td className="py-1 pr-2">{item.condition === 'restock' ? 'Back to stock' : 'Damaged'}</td>
              <td className="py-1 text-right tabular-nums">
                {formatMoney(item.refund_amount, { currency: '' })}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <section className="mt-2 ml-auto w-full max-w-[75mm] space-y-0.5">
        <Row label="Value of items returned" value={formatMoney(ret.refund_total)} strong />
        {Number(ret.udhaar_reduced) > 0 && (
          <Row label="Udhaar reduced" value={formatMoney(ret.udhaar_reduced)} />
        )}
        {Number(ret.exchange_credit) > 0 && (
          <Row
            label={`Used for new bill ${ret.exchange_sale_number}`}
            value={formatMoney(ret.exchange_credit)}
          />
        )}
        {Number(ret.payout) > 0 && (
          <Row
            label={`Given back: ${METHOD[ret.refund_method] ?? ''}${ret.refund_account_name ? ` (${ret.refund_account_name})` : ''}`}
            value={formatMoney(ret.payout)}
          />
        )}
      </section>
      {ret.voucher && (
        <div className="mt-3 border-2 border-dashed border-black p-3 text-center">
          <p className="text-[9pt] uppercase">Store credit voucher</p>
          <p className="font-mono text-[20pt] font-bold tracking-widest">{ret.voucher.code}</p>
          <p className="font-bold">Value {formatMoney(ret.voucher.amount)}</p>
          <p className="text-[8.5pt]">Show this code at the counter. Not exchangeable for cash.</p>
        </div>
      )}
      {ret.reason && <p className="mt-2">Reason: {ret.reason}</p>}
      {ret.late_approved && <p className="mt-1 text-[8.5pt]">Late return approved by staff.</p>}
      <div className="mt-8 flex justify-between gap-6 text-[9pt]">
        <span className="flex-1 border-t border-black pt-1">Customer signature</span>
        <span className="flex-1 border-t border-black pt-1 text-right">Staff signature</span>
      </div>
    </div>
  )
}
