import { formatMoney } from '@/lib/money'
import type { PromoStatus, PromoType } from '@/lib/types'

export const PROMO_TYPE_LABELS: Record<PromoType, string> = {
  percent: '% off',
  amount_off: 'Rs off',
  fixed_price: 'Fixed price',
}

export const STATUS_LABELS: Record<PromoStatus, string> = {
  running: 'Running',
  upcoming: 'Upcoming',
  ended: 'Ended',
  off: 'Off',
}

/** Big text on a promotion card: "20% off", "Rs 300 off", "Now Rs 1,500". */
export function offerText(type: PromoType, value: string): string {
  if (type === 'percent') return `${Number(value).toLocaleString('en-PK', { maximumFractionDigits: 2 })}% off`
  if (type === 'amount_off') return `${formatMoney(value)} off`
  return `Now ${formatMoney(value)}`
}

const pad = (n: number) => String(n).padStart(2, '0')

/** ISO date-time from the API → value for <input type="datetime-local"> in the browser's time. */
export function toLocalInput(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** <input type="datetime-local"> value → ISO date-time with the time zone, for the API. */
export function fromLocalInput(value: string): string {
  const d = new Date(value)
  return Number.isNaN(d.getTime()) ? '' : d.toISOString()
}

/** "5 Dec, 9:00 am" */
export function shortDateTime(iso: string): string {
  return new Date(iso).toLocaleString('en-PK', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })
}

/** Start of today and end of the 7th day, as datetime-local values (defaults for a new promotion). */
export function defaultDates(): { starts: string; ends: string } {
  const start = new Date()
  start.setHours(0, 0, 0, 0)
  const end = new Date(start)
  end.setDate(end.getDate() + 7)
  end.setMinutes(-1)
  return { starts: toLocalInput(start.toISOString()), ends: toLocalInput(end.toISOString()) }
}
