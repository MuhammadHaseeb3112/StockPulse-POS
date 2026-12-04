import { ScanBarcode } from 'lucide-react'
import { useState, type KeyboardEvent, type RefObject } from 'react'
import { Spinner, toast } from '@/components/ui'
import { useStockSearch } from '@/features/stock/api'
import { errorMessage } from '@/lib/errors'
import { formatMoney, formatQty } from '@/lib/money'
import { variantLabel, type StockRow } from '@/lib/types'
import { searchItems } from '../api'

/** Scan box: a scanner's code + Enter adds the exact item; typing shows a pick list. */
export function ItemFinder({
  onAdd,
  inputRef,
}: {
  onAdd: (row: StockRow) => void
  inputRef: RefObject<HTMLInputElement>
}) {
  const [term, setTerm] = useState('')
  const [busy, setBusy] = useState(false)
  const [notFound, setNotFound] = useState(false)
  const search = useStockSearch(term)
  const results = search.data?.results ?? []

  const add = (row: StockRow) => {
    onAdd(row)
    setTerm('')
    setNotFound(false)
    inputRef.current?.focus()
  }

  const onKey = async (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      setTerm('')
      return
    }
    if (e.key !== 'Enter') return
    e.preventDefault()
    const code = term.trim()
    if (!code) return
    // A scanner types the code and Enter quickly: ask the server now instead of waiting for the list.
    setBusy(true)
    try {
      const found = (await searchItems(code)).results
      const exact = found.find((r) => r.barcode === code || r.sku.toLowerCase() === code.toLowerCase())
      if (exact) add(exact)
      else if (found.length === 1) add(found[0])
      else setNotFound(found.length === 0)
    } catch (error) {
      toast(errorMessage(error), 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="relative">
      <label className="flex h-14 items-center gap-3 rounded-2xl border-2 border-line bg-surface px-4 focus-within:border-thread focus-within:ring-4 focus-within:ring-thread/20">
        <ScanBarcode className="size-6 text-muted" aria-hidden />
        <span className="sr-only">Scan or search item</span>
        <input
          ref={inputRef}
          value={term}
          onChange={(e) => {
            setTerm(e.target.value)
            setNotFound(false)
          }}
          onKeyDown={onKey}
          placeholder="Scan barcode or type item name (F2)"
          className="h-full w-full bg-transparent text-lg outline-none"
          autoFocus
          autoComplete="off"
        />
        {(busy || search.isFetching) && <Spinner />}
      </label>
      {notFound && (
        <p className="mt-2 text-sm font-semibold text-maroon dark:text-red-300">No item with this code.</p>
      )}
      {term.trim().length >= 2 && results.length > 0 && (
        <ul
          role="listbox"
          className="absolute inset-x-0 top-16 z-20 max-h-80 overflow-y-auto rounded-2xl border border-line bg-surface p-1 shadow-(--shadow-lift)"
        >
          {results.map((row) => (
            <li key={row.id}>
              <button
                type="button"
                role="option"
                aria-selected={false}
                onClick={() => add(row)}
                className="flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left hover:bg-surface-2"
              >
                <span className="min-w-0">
                  <span className="font-semibold">{row.product_name}</span>{' '}
                  <span className="text-muted">{variantLabel(row)}</span>
                  <span className="block font-mono text-xs text-muted">
                    {row.article_no} · {row.barcode}
                  </span>
                </span>
                <span className="shrink-0 text-right">
                  <span className="num block font-bold">{formatMoney(row.price)}</span>
                  <span className="num text-xs text-muted">{formatQty(row.stock, row.unit)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
