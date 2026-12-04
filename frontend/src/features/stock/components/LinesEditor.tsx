import { ScanBarcode, Trash2 } from 'lucide-react'
import { useState, type KeyboardEvent } from 'react'
import { Spinner } from '@/components/ui'
import { cn } from '@/lib/cn'
import { formatQty, normalizeDecimalInput } from '@/lib/money'
import { variantLabel, type StockRow } from '@/lib/types'
import { useStockSearch } from '../api'

export type Line = { row: StockRow; quantity: string }

/** Search or scan items and enter a quantity for each (receive / transfer). */
export function LinesEditor({ lines, onChange }: { lines: Line[]; onChange: (lines: Line[]) => void }) {
  const [term, setTerm] = useState('')
  const search = useStockSearch(term)
  const results = search.data?.results ?? []

  const add = (row: StockRow) => {
    if (!lines.some((l) => l.row.id === row.id)) onChange([...lines, { row, quantity: '1' }])
    setTerm('')
  }
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== 'Enter') return
    e.preventDefault()
    // A scanner types the barcode then Enter: pick the exact match.
    const exact = results.find(
      (r) => r.barcode === term.trim() || r.sku.toLowerCase() === term.trim().toLowerCase(),
    )
    if (exact) add(exact)
    else if (results.length === 1) add(results[0])
  }
  const setQty = (id: number, raw: string, allowDecimal: boolean) => {
    if (
      raw !== '' &&
      normalizeDecimalInput(raw, allowDecimal ? 3 : 0) === null &&
      !(allowDecimal && /^\d+\.$/.test(raw))
    )
      return
    onChange(lines.map((l) => (l.row.id === id ? { ...l, quantity: raw } : l)))
  }

  return (
    <div className="space-y-3">
      <div>
        <label className="flex h-11 items-center gap-2 rounded-xl border border-line bg-surface px-3 focus-within:border-thread focus-within:ring-2 focus-within:ring-thread/25">
          <ScanBarcode className="size-4 text-muted" aria-hidden />
          <span className="sr-only">Find item</span>
          <input
            value={term}
            onChange={(e) => setTerm(e.target.value)}
            onKeyDown={onKey}
            placeholder="Scan barcode or type name / article / SKU"
            className="h-full w-full bg-transparent text-base outline-none"
            autoFocus
          />
          {search.isFetching && <Spinner />}
        </label>
        {term.trim().length >= 2 && results.length > 0 && (
          <ul
            role="listbox"
            className="mt-2 max-h-64 overflow-y-auto rounded-xl border border-line bg-surface p-1 shadow-(--shadow-lift)"
          >
            {results.map((row) => (
              <li key={row.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={false}
                  onClick={() => add(row)}
                  className="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-surface-2"
                >
                  <span>
                    <span className="font-semibold">{row.product_name}</span>{' '}
                    <span className="text-muted">{variantLabel(row)}</span>
                    <span className="block font-mono text-xs text-muted">{row.sku}</span>
                  </span>
                  <span className="num text-xs text-muted">{formatQty(row.stock, row.unit)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {term.trim().length >= 2 && !search.isFetching && results.length === 0 && (
          <p className="mt-2 text-sm text-muted">No item found.</p>
        )}
      </div>

      {lines.length > 0 && (
        <ul className="divide-y divide-line rounded-xl border border-line">
          {lines.map((line) => (
            <li key={line.row.id} className="flex items-center gap-3 p-3">
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold">
                  {line.row.product_name}{' '}
                  <span className="font-normal text-muted">{variantLabel(line.row)}</span>
                </p>
                <p className="text-xs text-muted">
                  {line.row.sku} · now {formatQty(line.row.stock, line.row.unit)}
                </p>
              </div>
              <div
                className={cn(
                  'flex h-10 w-32 items-center gap-1 rounded-lg border bg-surface px-2',
                  line.quantity ? 'border-line' : 'border-maroon',
                )}
              >
                <input
                  aria-label={`Quantity of ${line.row.sku}`}
                  inputMode={line.row.allow_decimal ? 'decimal' : 'numeric'}
                  value={line.quantity}
                  onChange={(e) => setQty(line.row.id, e.target.value, line.row.allow_decimal)}
                  className="num w-full bg-transparent text-right font-semibold outline-none"
                />
                <span className="text-xs text-muted">{line.row.unit}</span>
              </div>
              <button
                type="button"
                aria-label={`Remove ${line.row.sku}`}
                onClick={() => onChange(lines.filter((l) => l.row.id !== line.row.id))}
                className="grid size-10 place-items-center rounded-lg text-muted hover:bg-maroon-light hover:text-maroon"
              >
                <Trash2 className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
