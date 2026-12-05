import { formatMoney } from '@/lib/money'
import type { PaymentAccount, UdhaarCustomerRow } from '@/lib/types'

const pad = (n: number) => String(n).padStart(2, '0')

/** YYYY-MM-DD in the browser's time (not UTC). */
export function isoDate(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export type RangePreset = 'today' | 'yesterday' | 'last7' | 'month' | 'last_month'

export const PRESET_LABELS: Record<RangePreset, string> = {
  today: 'Today',
  yesterday: 'Yesterday',
  last7: 'Last 7 days',
  month: 'This month',
  last_month: 'Last month',
}

export function presetRange(preset: RangePreset, now = new Date()): { from: string; to: string } {
  const day = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const shift = (days: number) => new Date(day.getFullYear(), day.getMonth(), day.getDate() + days)
  switch (preset) {
    case 'today':
      return { from: isoDate(day), to: isoDate(day) }
    case 'yesterday':
      return { from: isoDate(shift(-1)), to: isoDate(shift(-1)) }
    case 'last7':
      return { from: isoDate(shift(-6)), to: isoDate(day) }
    case 'month':
      return { from: isoDate(new Date(day.getFullYear(), day.getMonth(), 1)), to: isoDate(day) }
    case 'last_month':
      return {
        from: isoDate(new Date(day.getFullYear(), day.getMonth() - 1, 1)),
        to: isoDate(new Date(day.getFullYear(), day.getMonth(), 0)),
      }
  }
}

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

function parseIso(value: string): Date {
  const [y, m, d] = value.split('-').map(Number)
  return new Date(y, m - 1, d)
}

/** "Sat, 29 Nov 2026" */
export function formatDay(d: Date): string {
  return `${DAYS[d.getDay()]}, ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`
}

/** "10:26 AM" */
export function formatTime(d: Date): string {
  const h = d.getHours() % 12 || 12
  return `${h}:${pad(d.getMinutes())} ${d.getHours() < 12 ? 'AM' : 'PM'}`
}

/**
 * The exact period a report covers, with times:
 * "Sat, 29 Nov 2026, 12:00 AM – Sat, 5 Dec 2026, 10:26 AM (now) · 7 days".
 * A range that ends today stops at the current time; past days run to 11:59 PM.
 */
export function rangeLabel(range: { from: string; to: string }, now = new Date()): string {
  const from = parseIso(range.from)
  const to = parseIso(range.to)
  const days = Math.round((to.getTime() - from.getTime()) / 86_400_000) + 1
  const endTime = range.to === isoDate(now) ? `${formatTime(now)} (now)` : '11:59 PM'
  return `${formatDay(from)}, 12:00 AM – ${formatDay(to)}, ${endTime} · ${days} day${days === 1 ? '' : 's'}`
}

/** One WhatsApp reminder for all unpaid bills of a customer (Roman Urdu, like the bill reminder). */
export function customerReminderText(
  row: UdhaarCustomerRow,
  storeName: string,
  accounts: Pick<PaymentAccount, 'name' | 'account_number' | 'is_active' | 'account_type'>[],
): string {
  const payTo = accounts.filter((a) => a.is_active && a.account_type !== 'cash' && a.account_number)
  const bills = row.bills.map((b) => {
    const when = b.due_date ? (b.days_late > 0 ? `${b.days_late} din late` : `due ${b.due_date}`) : ''
    return `• ${b.number}: ${formatMoney(b.balance_due)}${when ? ` (${when})` : ''}`
  })
  return [
    `Assalam o Alaikum ${row.name},`,
    `${storeName} se yaad-dihani. Aap ka baqi udhaar:`,
    '',
    ...bills,
    '',
    `*Kul baqi: ${formatMoney(row.balance)}*`,
    ...(payTo.length
      ? ['', 'Payment yahan bhej sakte hain:', ...payTo.map((a) => `${a.name}: ${a.account_number}`)]
      : []),
    '',
    'Shukriya.',
  ].join('\n')
}

/** "-1,000" style numbers get a class for red text. */
export function isNegative(value: string | null | undefined): boolean {
  return Number(value) < 0
}
