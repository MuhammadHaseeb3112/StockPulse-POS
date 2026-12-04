import { describe, expect, it } from 'vitest'
import { barRects, canEncode, code128Pattern, code128Values } from './barcode'

describe('code128Pattern', () => {
  it('matches a reference encoder', () => {
    const cases: Array<[string, string]> = [
      [
        '200100000001',
        '11010011100110010011101100110110011011001100110110011001101100110011001101100110110110001100011101011',
      ],
      [
        'ABC-12',
        '11010010000101000110001000101100010001000110100110111001001110011011001110010110001010001100011101011',
      ],
      [
        'WW-101-M-BLACK',
        '110100100001110100011011101000110100110111001001110011010011101100100111001101001101110010111011000100110111001000101100010001101110101000110001000100011010110001110100100011001100011101011',
      ],
      [
        '8964000123456',
        '110100111001101101111010100001100110110011001100110110011101101110101110110001011110111011001110100101101110001100011101011',
      ],
      ['A1', '110100100001010001100010011100110100001001101100011101011'],
    ]
    for (const [text, bits] of cases) expect(code128Pattern(text), text).toBe(bits)
  })

  it('uses Code C for our numeric barcodes and Code B for text', () => {
    expect(code128Values('200100000001')[0]).toBe(105)
    expect(code128Values('200100000001')).toHaveLength(7)
    expect(code128Values('A-1')[0]).toBe(104)
  })

  it('rejects text a scanner cannot read back', () => {
    expect(canEncode('')).toBe(false)
    expect(canEncode('کرتا')).toBe(false)
    expect(() => code128Pattern('کرتا')).toThrow()
  })
})

describe('barRects', () => {
  it('groups bar modules', () => {
    expect(barRects('1101001')).toEqual([
      [0, 2],
      [3, 1],
      [6, 1],
    ])
  })
})
