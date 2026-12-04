/**
 * Product grid helpers (docs/BUSINESS_RULES.md §5): rows = sizes, columns = colors.
 * A cell with an empty quantity is not created. Price/cost cells left empty follow the base value.
 */

import type { VariantRow } from './api'

export type Cell = { qty: string; price: string; cost: string }
export type Cells = Record<string, Cell>

export const EMPTY_CELL: Cell = { qty: '', price: '', cost: '' }

export function cellKey(size: string, color: string): string {
  return `${size}\u0000${color}`
}

/** Axis values for the grid. No sizes → one row without size; same for colors. */
export function axes(sizes: string[], colors: string[]): { rows: string[]; cols: string[] } {
  return { rows: sizes.length ? sizes : [''], cols: colors.length ? colors : [''] }
}

/** Add a value to a list if it is new (case-insensitive). */
export function addUnique(list: string[], raw: string): string[] {
  const value = raw.replace(/\s+/g, ' ').trim()
  if (!value || list.some((v) => v.toLowerCase() === value.toLowerCase())) return list
  return [...list, value]
}

export type GridRowsResult = { rows: VariantRow[]; error: string | null }

/** Turn the grid into API rows. Only cells with a quantity (0 allowed) become variants. */
export function gridToRows(
  sizes: string[],
  colors: string[],
  cells: Cells,
  { allowCost, allowDecimal }: { allowCost: boolean; allowDecimal: boolean },
): GridRowsResult {
  const { rows, cols } = axes(sizes, colors)
  const out: VariantRow[] = []
  for (const size of rows) {
    for (const color of cols) {
      const cell = cells[cellKey(size, color)]
      if (!cell || cell.qty.trim() === '') continue
      const qty = cell.qty.trim()
      if (!/^\d+(\.\d{1,3})?$/.test(qty)) {
        return {
          rows: [],
          error: `Quantity for ${[size, color].filter(Boolean).join(' / ') || 'this item'} is not valid.`,
        }
      }
      if (!allowDecimal && qty.includes('.') && Number(qty) % 1 !== 0) {
        return { rows: [], error: 'This unit takes whole numbers only.' }
      }
      const row: VariantRow = { size, color, quantity: qty }
      if (cell.price.trim()) row.sale_price = cell.price.trim()
      if (allowCost && cell.cost.trim()) row.cost_price = cell.cost.trim()
      out.push(row)
    }
  }
  if (out.length === 0) return { rows: [], error: 'Enter a quantity in at least one cell (0 is fine).' }
  return { rows: out, error: null }
}

/** Fill one field in many cells. `only` limits to a row (size) or column (color). */
export function fillCells(
  cells: Cells,
  sizes: string[],
  colors: string[],
  field: keyof Cell,
  value: string,
  only?: { size?: string; color?: string },
): Cells {
  const { rows, cols } = axes(sizes, colors)
  const next = { ...cells }
  for (const size of rows) {
    if (only?.size !== undefined && only.size !== size) continue
    for (const color of cols) {
      if (only?.color !== undefined && only.color !== color) continue
      const key = cellKey(size, color)
      next[key] = { ...(next[key] ?? EMPTY_CELL), [field]: value }
    }
  }
  return next
}
