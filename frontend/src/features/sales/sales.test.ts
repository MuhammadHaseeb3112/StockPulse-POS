import { describe, expect, it } from 'vitest'
import { fromPaisa, toPaisa } from '@/lib/money'
import type { Sale } from '@/lib/types'
import { billText, waLink, waNumber } from './whatsapp'

describe('paisa helpers', () => {
  it('adds money without float errors', () => {
    const sum = toPaisa('0.1') + toPaisa('0.2')
    expect(fromPaisa(sum)).toBe('0.30')
    expect(toPaisa('1,250.5')).toBe(125050)
    expect(toPaisa('')).toBe(0)
    expect(toPaisa('abc')).toBe(0)
    expect(fromPaisa(-5)).toBe('-0.05')
  })
})

describe('whatsapp', () => {
  it('turns a Pakistani mobile into a wa.me number', () => {
    expect(waNumber('03001234567')).toBe('923001234567')
    expect(waNumber('923001234567')).toBe('923001234567')
    expect(waNumber('')).toBe('')
    expect(waLink('Hi', '03001234567')).toBe('https://wa.me/923001234567?text=Hi')
  })

  it('writes a short bill with udhaar', () => {
    const sale = {
      number: 'S-MAIN-000007',
      created_at: '2026-12-04T10:00:00Z',
      status: 'completed',
      items: [
        {
          product_name: 'Lawn',
          size: '',
          color: 'Red',
          quantity: '2.500',
          unit_short: 'm',
          line_total: '1000.00',
        },
      ],
      discount_total: '0.00',
      total: '1000.00',
      paid_total: '400.00',
      balance_due: '600.00',
      due_date: '2026-12-10',
    } as unknown as Sale
    const text = billText(sale, { name: 'Kapra Ghar', phone: '0300 1112223' })
    expect(text).toContain('*Kapra Ghar*')
    expect(text).toContain('Lawn (Red) × 2.5 m = Rs 1,000.00')
    expect(text).toContain('*Udhaar left: Rs 600.00* (due 2026-12-10)')
    expect(text).not.toContain('\n\n\n')
  })
})
