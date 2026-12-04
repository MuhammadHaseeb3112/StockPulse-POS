import type { LabelMode } from '@/lib/types'
import type { LabelRow } from './api'

/** Label sizes in mm (docs/BUSINESS_RULES.md §7). A4 = 24 per sheet (3 × 8, 63.5 × 33.9 mm). */
export const LABEL_SIZE: Record<LabelMode, { w: number; h: number }> = {
  a4_sheet: { w: 63.5, h: 33.9 },
  label_printer: { w: 38, h: 25 },
}

export const PER_SHEET = 24

/** Every copy as its own label, in list order. */
export function expandCopies(rows: LabelRow[]): LabelRow[] {
  return rows.flatMap((row) => Array.from({ length: Math.max(0, row.copies) }, () => row))
}
