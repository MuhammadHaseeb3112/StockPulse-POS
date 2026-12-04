import type { Sale, Store } from '@/lib/types'
import { BillDocument, type PaperSize } from './BillDocument'
import { PrintPortal } from './PrintPortal'

export function BillPrint({ sale, store, paper }: { sale: Sale; store: Store; paper: PaperSize }) {
  return (
    <PrintPortal paper={paper}>
      <BillDocument sale={sale} store={store} />
    </PrintPortal>
  )
}
