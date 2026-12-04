import { formatMoney } from '@/lib/money'
import type { LabelMode } from '@/lib/types'
import type { LabelRow } from '../api'
import { LABEL_SIZE } from '../layout'
import { Barcode } from './Barcode'

/** Whole rupees without ".00" so the price stays big on small tags. */
function labelPrice(price: string): string {
  const text = formatMoney(price)
  return text.endsWith('.00') ? text.slice(0, -3) : text
}

function details(row: LabelRow): string {
  const size = row.size ? (row.allow_decimal ? `W: ${row.size}` : row.size) : ''
  return [row.article_no, size, row.color].filter(Boolean).join(' · ')
}

/** One printed tag: shop, product, article/size/color, price, barcode + number. Never cost. */
export function LabelCard({ row, store, mode }: { row: LabelRow; store: string; mode: LabelMode }) {
  const { w, h } = LABEL_SIZE[mode]
  const small = mode === 'label_printer'
  return (
    <div
      className="flex flex-col overflow-hidden bg-white text-black"
      style={{
        width: `${w}mm`,
        height: `${h}mm`,
        padding: small ? '1.2mm 1.5mm' : '2mm 3mm',
        fontFamily: 'Arial, Helvetica, sans-serif',
        lineHeight: 1.15,
      }}
    >
      <div className="flex items-baseline justify-between gap-1">
        <span className="truncate font-bold uppercase" style={{ fontSize: small ? '5.5pt' : '6.5pt' }}>
          {store}
        </span>
        <span className="shrink-0 font-bold whitespace-nowrap" style={{ fontSize: small ? '9pt' : '11pt' }}>
          {labelPrice(row.price)}
          {row.allow_decimal && <span style={{ fontSize: small ? '6pt' : '7pt' }}>/{row.unit}</span>}
        </span>
      </div>
      <p className="truncate font-semibold" style={{ fontSize: small ? '6.5pt' : '8pt' }}>
        {row.product_name}
      </p>
      <p className="truncate" style={{ fontSize: small ? '5.5pt' : '6.5pt' }}>
        {details(row)}
      </p>
      <div className="flex min-h-0 flex-1 justify-center" style={{ marginTop: small ? '0.6mm' : '1mm' }}>
        <Barcode
          value={row.barcode}
          moduleMm={small ? 0.25 : 0.375}
          maxWidthMm={w - (small ? 3 : 6)}
          className="block h-full"
        />
      </div>
      <div
        className={row.sku ? 'flex justify-between gap-1' : 'flex justify-center'}
        style={{ fontSize: small ? '5.5pt' : '6.5pt', marginTop: '0.4mm' }}
      >
        <span className="tracking-wider">{row.barcode}</span>
        {row.sku && <span className="truncate">{row.sku}</span>}
      </div>
    </div>
  )
}
