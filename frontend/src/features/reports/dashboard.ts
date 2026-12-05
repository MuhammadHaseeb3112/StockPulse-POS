import { formatMoney } from '@/lib/money'
import type { PaymentAccount, SaleListRow } from '@/lib/types'

/** Whole days between a due date (YYYY-MM-DD) and today (YYYY-MM-DD). 0 = due today. */
export function daysLate(dueDate: string | null, today: string): number {
  if (!dueDate) return 0
  const ms = Date.parse(`${today}T00:00:00Z`) - Date.parse(`${dueDate}T00:00:00Z`)
  return Math.max(0, Math.round(ms / 86_400_000))
}

/** "+12%" / "−5%" against yesterday, or '' when there is nothing to compare. */
export function changeText(today: string, yesterday: string): string {
  const t = Number(today)
  const y = Number(yesterday)
  if (!(y > 0)) return ''
  const pct = Math.round(((t - y) / y) * 100)
  if (pct === 0) return 'Same as yesterday'
  return `${pct > 0 ? '+' : '−'}${Math.abs(pct)}% vs yesterday`
}

/** Bar heights in % of the tallest value (at least 2% for a non-zero value so it stays visible). */
export function barHeights(values: string[]): number[] {
  const nums = values.map((v) => Math.max(0, Number(v) || 0))
  const max = Math.max(...nums, 0)
  if (max === 0) return nums.map(() => 0)
  return nums.map((n) => (n === 0 ? 0 : Math.max(2, (n / max) * 100)))
}

/** WhatsApp reminder for one udhaar bill (Roman Urdu greeting, as the khata reminder). */
export function reminderText(
  bill: SaleListRow,
  storeName: string,
  accounts: Pick<PaymentAccount, 'name' | 'account_number' | 'is_active' | 'account_type'>[],
  today: string,
): string {
  const late = daysLate(bill.due_date, today)
  const date = new Date(bill.created_at).toLocaleDateString('en-PK', { dateStyle: 'medium' })
  const payTo = accounts.filter((a) => a.is_active && a.account_type !== 'cash' && a.account_number)
  const lines = [
    `Assalam o Alaikum ${bill.customer_name || ''},`.replace(' ,', ','),
    `${storeName} se yaad-dihani:`,
    '',
    `Bill ${bill.number} · ${date}`,
    `Total: ${formatMoney(bill.total)}`,
    `Paid: ${formatMoney(bill.paid_total)}`,
    `*Baqi: ${formatMoney(bill.balance_due)}*`,
    bill.due_date ? `Due date: ${bill.due_date}${late > 0 ? ` (${late} din late)` : ' (aaj)'}` : '',
    ...(payTo.length
      ? ['', 'Payment yahan bhej sakte hain:', ...payTo.map((a) => `${a.name}: ${a.account_number}`)]
      : []),
    '',
    'Shukriya.',
  ]
  return lines
    .filter((line, i, all) => line !== '' || (i > 0 && all[i - 1] !== ''))
    .join('\n')
    .trim()
}
