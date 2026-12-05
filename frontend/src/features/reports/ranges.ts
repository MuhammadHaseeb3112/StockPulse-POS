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
