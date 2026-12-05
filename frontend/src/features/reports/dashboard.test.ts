import { describe, expect, it } from 'vitest'
import type { SaleListRow } from '@/lib/types'
import { barHeights, changeText, daysLate, reminderText } from './dashboard'

const bill: SaleListRow = {
  id: 1,
  number: 'S-MAIN-000012',
  created_at: '2026-11-28T10:00:00+05:00',
  branch: 1,
  branch_code: 'MAIN',
  cashier_name: 'Ali',
  customer: 3,
  customer_name: 'Asif',
  customer_phone: '03001234567',
  status: 'completed',
  total: '5000.00',
  paid_total: '2000.00',
  balance_due: '3000.00',
  payment_status: 'partial',
  due_date: '2026-12-01',
}

describe('dashboard helpers', () => {
  it('counts late days', () => {
    expect(daysLate('2026-12-01', '2026-12-05')).toBe(4)
    expect(daysLate('2026-12-05', '2026-12-05')).toBe(0)
    expect(daysLate(null, '2026-12-05')).toBe(0)
  })

  it('compares with yesterday', () => {
    expect(changeText('1200.00', '1000.00')).toBe('+20% vs yesterday')
    expect(changeText('500.00', '1000.00')).toBe('−50% vs yesterday')
    expect(changeText('500.00', '0.00')).toBe('')
  })

  it('scales bars', () => {
    expect(barHeights(['0', '50', '100'])).toEqual([0, 50, 100])
    expect(barHeights(['1', '1000'])).toEqual([2, 100])
    expect(barHeights(['0.00', '0.00'])).toEqual([0, 0])
  })

  it('writes the reminder with bill and accounts', () => {
    const text = reminderText(
      bill,
      'Kapra Ghar',
      [
        { name: 'JazzCash', account_number: '03009998888', is_active: true, account_type: 'jazzcash' },
        { name: 'Old bank', account_number: '123', is_active: false, account_type: 'bank' },
      ],
      '2026-12-05',
    )
    expect(text).toContain('Assalam o Alaikum Asif,')
    expect(text).toContain('Bill S-MAIN-000012')
    expect(text).toContain('*Baqi: Rs 3,000.00*')
    expect(text).toContain('(4 din late)')
    expect(text).toContain('JazzCash: 03009998888')
    expect(text).not.toContain('Old bank')
  })
})
