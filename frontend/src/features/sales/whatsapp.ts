import { formatMoney, formatQty } from '@/lib/money'
import type { Sale, Store } from '@/lib/types'

/** 03001234567 → 923001234567 (wa.me needs the country code). Anything else → ''. */
export function waNumber(phone: string): string {
  const digits = (phone || '').replace(/\D/g, '')
  if (/^03\d{9}$/.test(digits)) return `92${digits.slice(1)}`
  if (/^923\d{9}$/.test(digits)) return digits
  return ''
}

function itemLine(item: Sale['items'][number]): string {
  const variant = [item.size, item.color].filter(Boolean).join(' / ')
  const name = variant ? `${item.product_name} (${variant})` : item.product_name
  return `${name} × ${formatQty(item.quantity, item.unit_short)} = ${formatMoney(item.line_total)}`
}

/** Plain-text bill for WhatsApp. */
export function billText(sale: Sale, store: Pick<Store, 'name' | 'phone'>): string {
  const date = new Date(sale.created_at).toLocaleString('en-PK', { dateStyle: 'medium', timeStyle: 'short' })
  const lines = [
    `*${store.name}*`,
    `Bill ${sale.number} · ${date}`,
    sale.status === 'voided' ? '*VOIDED*' : '',
    '',
    ...sale.items.map(itemLine),
    '',
    Number(sale.discount_total) > 0 ? `Discount: ${formatMoney(sale.discount_total)}` : '',
    `*Total: ${formatMoney(sale.total)}*`,
    `Paid: ${formatMoney(sale.paid_total)}`,
    Number(sale.balance_due) > 0
      ? `*Udhaar left: ${formatMoney(sale.balance_due)}*${sale.due_date ? ` (due ${sale.due_date})` : ''}`
      : '',
    '',
    `Thank you for shopping${store.phone ? ` · ${store.phone}` : ''}`,
  ]
  return lines
    .filter((line, i, all) => line !== '' || (i > 0 && all[i - 1] !== ''))
    .join('\n')
    .trim()
}

export function waLink(text: string, phone = ''): string {
  const to = waNumber(phone)
  return `https://wa.me/${to}?text=${encodeURIComponent(text)}`
}
