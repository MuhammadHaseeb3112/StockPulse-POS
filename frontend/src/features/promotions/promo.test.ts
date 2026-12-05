import { describe, expect, it } from 'vitest'
import { defaultDates, fromLocalInput, offerText, toLocalInput } from './promo'

describe('promotion helpers', () => {
  it('writes the offer', () => {
    expect(offerText('percent', '20.00')).toBe('20% off')
    expect(offerText('percent', '12.50')).toBe('12.5% off')
    expect(offerText('amount_off', '300.00')).toContain('300')
    expect(offerText('fixed_price', '1500.00')).toMatch(/^Now .*1,500/)
  })

  it('round-trips local date-times', () => {
    const local = '2026-12-20T09:30'
    expect(toLocalInput(fromLocalInput(local))).toBe(local)
    expect(fromLocalInput('')).toBe('')
  })

  it('defaults to a 7 day sale ending just before midnight', () => {
    const { starts, ends } = defaultDates()
    expect(starts.endsWith('T00:00')).toBe(true)
    expect(ends.endsWith('T23:59')).toBe(true)
    expect(new Date(ends).getTime() - new Date(starts).getTime()).toBe((7 * 24 * 60 - 1) * 60 * 1000)
  })
})
