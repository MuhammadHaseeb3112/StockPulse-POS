import { MessageCircle, Printer } from 'lucide-react'
import { useState } from 'react'
import { Button } from '@/components/ui'
import type { Sale, Store } from '@/lib/types'
import { getPaper, setPaper } from '../paper'
import { billText, waLink } from '../whatsapp'
import type { PaperSize } from './BillDocument'
import { BillPrint } from './BillPrint'

/** Print (A4/A5) and WhatsApp share for one bill. */
export function BillActions({ sale, store }: { sale: Sale; store: Store }) {
  const [paper, setPaperState] = useState<PaperSize>(getPaper)
  const choose = (next: PaperSize) => {
    setPaper(next)
    setPaperState(next)
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex rounded-xl border border-line p-0.5" role="radiogroup" aria-label="Paper size">
        {(['a5', 'a4'] as const).map((size) => (
          <button
            key={size}
            type="button"
            role="radio"
            aria-checked={paper === size}
            onClick={() => choose(size)}
            className={
              paper === size
                ? 'rounded-lg bg-ink px-3 py-1.5 text-sm font-semibold text-linen dark:bg-thread dark:text-ink'
                : 'rounded-lg px-3 py-1.5 text-sm font-semibold text-muted'
            }
          >
            {size.toUpperCase()}
          </button>
        ))}
      </div>
      <Button variant="secondary" onClick={() => window.print()}>
        <Printer className="size-4" aria-hidden /> Print
      </Button>
      <Button asChild variant="secondary">
        <a href={waLink(billText(sale, store), sale.customer_phone)} target="_blank" rel="noreferrer">
          <MessageCircle className="size-4" aria-hidden /> WhatsApp
        </a>
      </Button>
      <BillPrint sale={sale} store={store} paper={paper} />
    </div>
  )
}
