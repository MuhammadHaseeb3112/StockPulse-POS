import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import type { PaperSize } from './BillDocument'

const PAGE: Record<PaperSize, string> = {
  a4: '@page { size: A4 portrait; margin: 12mm; }',
  a5: '@page { size: A5 portrait; margin: 8mm; }',
}

/** Hidden on screen; the only thing printed while mounted (see `.print-root` in index.css). */
export function PrintPortal({ paper, children }: { paper: PaperSize; children: ReactNode }) {
  return createPortal(
    <div className="print-root">
      <style>{PAGE[paper]}</style>
      {children}
    </div>,
    document.body,
  )
}
