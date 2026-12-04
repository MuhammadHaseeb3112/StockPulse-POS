import { describe, expect, it } from 'vitest'
import { addUnique, cellKey, fillCells, gridToRows, type Cells } from './grid'

const opts = { allowCost: true, allowDecimal: false }

describe('addUnique', () => {
  it('trims, collapses spaces and skips duplicates case-insensitively', () => {
    expect(addUnique(['Red'], '  Navy   Blue ')).toEqual(['Red', 'Navy Blue'])
    expect(addUnique(['Red'], 'red')).toEqual(['Red'])
    expect(addUnique(['Red'], '   ')).toEqual(['Red'])
  })
})

describe('gridToRows', () => {
  it('makes a variant only for cells with a quantity (0 allowed)', () => {
    const cells: Cells = {
      [cellKey('M', 'Red')]: { qty: '5', price: '1500', cost: '900' },
      [cellKey('M', 'Blue')]: { qty: '0', price: '', cost: '' },
      [cellKey('L', 'Red')]: { qty: '', price: '2000', cost: '' },
    }
    const { rows, error } = gridToRows(['M', 'L'], ['Red', 'Blue'], cells, opts)
    expect(error).toBeNull()
    expect(rows).toEqual([
      { size: 'M', color: 'Red', quantity: '5', sale_price: '1500', cost_price: '900' },
      { size: 'M', color: 'Blue', quantity: '0' },
    ])
  })

  it('drops cost when the user may not see cost', () => {
    const cells: Cells = { [cellKey('', '')]: { qty: '2', price: '', cost: '700' } }
    const { rows } = gridToRows([], [], cells, { allowCost: false, allowDecimal: false })
    expect(rows).toEqual([{ size: '', color: '', quantity: '2' }])
  })

  it('rejects decimals for whole-number units but allows them for meters', () => {
    const cells: Cells = { [cellKey('', 'Black')]: { qty: '2.5', price: '', cost: '' } }
    expect(gridToRows([], ['Black'], cells, opts).error).toMatch(/whole numbers/)
    expect(gridToRows([], ['Black'], cells, { allowCost: true, allowDecimal: true }).rows).toHaveLength(1)
  })

  it('reports bad input and an empty grid', () => {
    const bad: Cells = { [cellKey('S', '')]: { qty: 'abc', price: '', cost: '' } }
    expect(gridToRows(['S'], [], bad, opts).error).toMatch(/S/)
    expect(gridToRows(['S'], [], {}, opts).error).toMatch(/at least one cell/)
  })
})

describe('fillCells', () => {
  it('fills all, one row or one column', () => {
    const all = fillCells({}, ['M', 'L'], ['Red', 'Blue'], 'qty', '3')
    expect(Object.values(all).every((c) => c.qty === '3')).toBe(true)
    expect(Object.keys(all)).toHaveLength(4)

    const row = fillCells(all, ['M', 'L'], ['Red', 'Blue'], 'price', '999', { size: 'L' })
    expect(row[cellKey('L', 'Red')].price).toBe('999')
    expect(row[cellKey('M', 'Red')].price).toBe('')

    const col = fillCells({}, ['M', 'L'], ['Red', 'Blue'], 'qty', '1', { color: 'Blue' })
    expect(Object.keys(col).sort()).toEqual([cellKey('L', 'Blue'), cellKey('M', 'Blue')].sort())
  })
})
