import { describe, expect, it } from 'vitest'
import { labelsLink, requestFromParams, type LabelRow } from './api'
import { expandCopies } from './layout'

const row = (variant: number, copies: number) => ({ variant, copies }) as LabelRow

describe('label links', () => {
  it('round-trips variants and copies', () => {
    const link = labelsLink([
      { variant: 4, copies: 3 },
      { variant: 9, copies: 1 },
    ])
    const params = new URLSearchParams(link.split('?')[1])
    expect(requestFromParams(params)).toEqual({
      lines: [
        { variant: 4, copies: 3 },
        { variant: 9, copies: 1 },
      ],
      products: [],
    })
  })

  it('leaves copies to the server when not given, and reads a product', () => {
    expect(requestFromParams(new URLSearchParams('variants=5,6'))?.lines).toEqual([
      { variant: 5, copies: null },
      { variant: 6, copies: null },
    ])
    expect(requestFromParams(new URLSearchParams('product=12'))).toEqual({ lines: [], products: [12] })
  })

  it('ignores junk and caps copies', () => {
    expect(requestFromParams(new URLSearchParams('variants=abc,-1'))).toBeNull()
    expect(requestFromParams(new URLSearchParams('variants=3&copies=9999'))?.lines?.[0]?.copies).toBe(500)
    expect(requestFromParams(new URLSearchParams('variants=3&copies=x'))?.lines?.[0]?.copies).toBeNull()
  })
})

describe('expandCopies', () => {
  it('repeats each item by copies and skips zero', () => {
    expect(expandCopies([row(1, 2), row(2, 0), row(3, 1)]).map((r) => r.variant)).toEqual([1, 1, 3])
  })
})
