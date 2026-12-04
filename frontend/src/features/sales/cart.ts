import { variantLabel, type StockRow } from '@/lib/types'
import type { CartLine } from './api'

export function newKey() {
  return crypto.randomUUID()
}

/** A found item as a new cart line (pieces start at 1; meter/yard waits for the length). */
export function toLine(row: StockRow): CartLine {
  return {
    key: newKey(),
    variant: row.id,
    name: row.product_name,
    detail: [row.article_no, variantLabel(row)].join(' · '),
    unit: row.unit,
    allowDecimal: row.allow_decimal,
    price: row.price,
    stock: row.stock,
    quantity: row.allow_decimal ? '' : '1',
    discount: '',
  }
}
