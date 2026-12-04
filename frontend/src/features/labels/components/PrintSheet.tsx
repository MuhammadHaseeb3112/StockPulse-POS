import { createPortal } from 'react-dom'
import type { LabelMode } from '@/lib/types'
import type { LabelRow } from '../api'
import { expandCopies, LABEL_SIZE, PER_SHEET } from '../layout'
import { LabelCard } from './LabelCard'

const PAGE_CSS: Record<LabelMode, string> = {
  // A4 sticker sheet 3 × 8 (63.5 × 33.9 mm, 12.9 mm top, 6.5 mm left, 2.5 mm column gap).
  a4_sheet: '@page { size: A4 portrait; margin: 0; }',
  label_printer: `@page { size: ${LABEL_SIZE.label_printer.w}mm ${LABEL_SIZE.label_printer.h}mm; margin: 0; }`,
}

/** Hidden on screen; the only thing printed while the label screen is open. */
export function PrintSheet({ rows, store, mode }: { rows: LabelRow[]; store: string; mode: LabelMode }) {
  const labels = expandCopies(rows)
  const pages: LabelRow[][] = []
  for (let i = 0; i < labels.length; i += PER_SHEET) pages.push(labels.slice(i, i + PER_SHEET))
  const body =
    mode === 'a4_sheet'
      ? pages.map((page, p) => (
          <div
            key={p}
            style={{
              display: 'grid',
              gridTemplateColumns: `repeat(3, ${LABEL_SIZE.a4_sheet.w}mm)`,
              gridAutoRows: `${LABEL_SIZE.a4_sheet.h}mm`,
              columnGap: '2.5mm',
              padding: '12.9mm 6.5mm 0',
              height: '296mm',
              overflow: 'hidden',
              breakAfter: p < pages.length - 1 ? 'page' : 'auto',
            }}
          >
            {page.map((row, i) => (
              <LabelCard key={i} row={row} store={store} mode={mode} />
            ))}
          </div>
        ))
      : labels.map((row, i) => (
          <div key={i} style={{ breakAfter: i < labels.length - 1 ? 'page' : 'auto' }}>
            <LabelCard row={row} store={store} mode={mode} />
          </div>
        ))
  return createPortal(
    <div className="print-root">
      <style>{PAGE_CSS[mode]}</style>
      {body}
    </div>,
    document.body,
  )
}
