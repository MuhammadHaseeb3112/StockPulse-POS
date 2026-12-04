import { describe, expect, it } from 'vitest'
import { formatMoney, formatQty, normalizeDecimalInput } from './money'

describe('formatMoney', () => {
  it('formats API strings without floats', () => {
    expect(formatMoney('3700.00')).toBe('Rs 3,700.00')
    expect(formatMoney('1234567.5')).toBe('Rs 1,234,567.50')
    expect(formatMoney('0')).toBe('Rs 0.00')
    expect(formatMoney('-300')).toBe('-Rs 300.00')
    expect(formatMoney('-0.00')).toBe('Rs 0.00')
    // A float would show 0.30000000000000004; strings stay exact.
    expect(formatMoney('99999999999.99')).toBe('Rs 99,999,999,999.99')
  })

  it('shows a dash for bad values', () => {
    expect(formatMoney(null)).toBe('—')
    expect(formatMoney('')).toBe('—')
    expect(formatMoney('abc')).toBe('—')
  })
})

describe('formatQty', () => {
  it('drops trailing zeros and adds the unit', () => {
    expect(formatQty('2.500', 'm')).toBe('2.5 m')
    expect(formatQty('3.000', 'pc')).toBe('3 pc')
    expect(formatQty('1250.125')).toBe('1,250.125')
    expect(formatQty('-1.000')).toBe('-1')
  })
})

describe('normalizeDecimalInput', () => {
  it('accepts valid typing', () => {
    expect(normalizeDecimalInput('1,500.5', 2)).toBe('1500.5')
    expect(normalizeDecimalInput('12.', 2)).toBe('12')
    expect(normalizeDecimalInput('2.125', 3)).toBe('2.125')
  })

  it('rejects too many decimals, letters and decimals for whole units', () => {
    expect(normalizeDecimalInput('1.234', 2)).toBeNull()
    expect(normalizeDecimalInput('12a', 2)).toBeNull()
    expect(normalizeDecimalInput('2.5', 0)).toBeNull()
    expect(normalizeDecimalInput('', 2)).toBeNull()
  })
})
