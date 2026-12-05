import { describe, expect, it } from 'vitest'
import type { UdhaarCustomerRow } from '@/lib/types'
import { customerReminderText, isoDate, presetRange, rangeLabel } from './ranges'

describe('report ranges', () => {
  const now = new Date(2026, 11, 5, 15, 30) // 5 Dec 2026, 3:30 pm

  it('builds preset ranges in local time', () => {
    expect(isoDate(now)).toBe('2026-12-05')
    expect(presetRange('today', now)).toEqual({ from: '2026-12-05', to: '2026-12-05' })
    expect(presetRange('yesterday', now)).toEqual({ from: '2026-12-04', to: '2026-12-04' })
    expect(presetRange('last7', now)).toEqual({ from: '2026-11-29', to: '2026-12-05' })
    expect(presetRange('month', now)).toEqual({ from: '2026-12-01', to: '2026-12-05' })
    expect(presetRange('last_month', now)).toEqual({ from: '2026-11-01', to: '2026-11-30' })
    expect(presetRange('last_month', new Date(2026, 0, 10))).toEqual({ from: '2025-12-01', to: '2025-12-31' })
  })

  it('labels the exact period with dates, times and day count', () => {
    expect(rangeLabel(presetRange('last7', now), now)).toBe(
      'Sun, 29 Nov 2026, 12:00 AM – Sat, 5 Dec 2026, 3:30 PM (now) · 7 days',
    )
    expect(rangeLabel(presetRange('last_month', now), now)).toBe(
      'Sun, 1 Nov 2026, 12:00 AM – Mon, 30 Nov 2026, 11:59 PM · 30 days',
    )
    expect(rangeLabel(presetRange('yesterday', now), now)).toBe(
      'Fri, 4 Dec 2026, 12:00 AM – Fri, 4 Dec 2026, 11:59 PM · 1 day',
    )
  })

  it('writes one reminder for all bills of a customer', () => {
    const row: UdhaarCustomerRow = {
      customer: 1,
      name: 'Bilal',
      phone: '03111111111',
      balance: '1600.00',
      oldest_due_date: '2026-10-26',
      max_days_late: 40,
      bills: [
        {
          id: 1,
          number: 'S-MAIN-000001',
          created_at: '',
          branch_code: 'MAIN',
          total: '1500.00',
          paid_total: '500.00',
          balance_due: '1000.00',
          due_date: '2026-10-26',
          days_late: 40,
        },
        {
          id: 2,
          number: 'S-MAIN-000009',
          created_at: '',
          branch_code: 'MAIN',
          total: '600.00',
          paid_total: '0.00',
          balance_due: '600.00',
          due_date: '2026-12-10',
          days_late: 0,
        },
      ],
    }
    const text = customerReminderText(row, 'Kapra Ghar', [
      { name: 'Meezan', account_number: '0101', is_active: true, account_type: 'bank' },
    ])
    expect(text).toContain('Assalam o Alaikum Bilal,')
    expect(text).toContain('S-MAIN-000001: Rs 1,000.00 (40 din late)')
    expect(text).toContain('S-MAIN-000009: Rs 600.00 (due 2026-12-10)')
    expect(text).toContain('*Kul baqi: Rs 1,600.00*')
    expect(text).toContain('Meezan: 0101')
  })
})
