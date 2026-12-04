import { ArrowLeft, Printer, ScanBarcode, Tags, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Button, Card, EmptyState, Select, Spinner } from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { useStockSearch } from '@/features/stock/api'
import { errorMessage } from '@/lib/errors'
import { formatMoney, formatQty } from '@/lib/money'
import { variantLabel, type LabelMode, type StockRow } from '@/lib/types'
import { requestFromParams, useLabelSheet, type LabelRow, type LabelRequest } from '../api'
import { LabelCard } from '../components/LabelCard'
import { PrintSheet } from '../components/PrintSheet'
import { expandCopies, PER_SHEET } from '../layout'

const PREVIEW = 6

const MODE_OPTIONS: Array<{ value: LabelMode; label: string }> = [
  { value: 'a4_sheet', label: 'A4 sheet (24 labels per page)' },
  { value: 'label_printer', label: 'Label printer (38 × 25 mm)' },
]

function merge(current: LabelRow[], incoming: LabelRow[]): LabelRow[] {
  const seen = new Set(current.map((r) => r.variant))
  return [...current, ...incoming.filter((r) => !seen.has(r.variant))]
}

function ItemSearch({ onPick }: { onPick: (row: StockRow) => void }) {
  const [term, setTerm] = useState('')
  const search = useStockSearch(term)
  const results = search.data?.results ?? []
  const pick = (row: StockRow) => {
    onPick(row)
    setTerm('')
  }
  return (
    <div>
      <label className="flex h-11 items-center gap-2 rounded-xl border border-line bg-surface px-3 focus-within:border-thread focus-within:ring-2 focus-within:ring-thread/25">
        <ScanBarcode className="size-4 text-muted" aria-hidden />
        <span className="sr-only">Add item</span>
        <input
          value={term}
          onChange={(e) => setTerm(e.target.value)}
          onKeyDown={(e) => {
            if (e.key !== 'Enter') return
            e.preventDefault()
            const exact = results.find(
              (r) => r.barcode === term.trim() || r.sku.toLowerCase() === term.trim().toLowerCase(),
            )
            if (exact) pick(exact)
            else if (results.length === 1) pick(results[0])
          }}
          placeholder="Scan barcode or type name / article / SKU to add"
          className="h-full w-full bg-transparent text-base outline-none"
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
                onClick={() => pick(row)}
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
  )
}

export default function LabelsPage() {
  const me = useCurrentUser()
  const [params] = useSearchParams()
  const sheet = useLabelSheet()
  const [rows, setRows] = useState<LabelRow[]>([])
  const [mode, setMode] = useState<LabelMode>(me.store.label_mode)
  const [storeName, setStoreName] = useState(me.store.name)
  const loaded = useRef(false)

  const load = (body: LabelRequest) =>
    sheet.mutate(body, {
      onSuccess: (data) => {
        setStoreName(data.store_name)
        setRows((current) => merge(current, data.lines))
      },
    })

  useEffect(() => {
    if (loaded.current) return
    loaded.current = true
    const request = requestFromParams(params)
    if (request) load(request)
    // Runs once for the link that opened this screen.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const setCopies = (variant: number, raw: string) => {
    if (raw !== '' && !/^\d{1,3}$/.test(raw)) return
    const copies = raw === '' ? 0 : Math.min(Number(raw), 500)
    setRows((current) => current.map((r) => (r.variant === variant ? { ...r, copies } : r)))
  }

  const total = rows.reduce((sum, r) => sum + r.copies, 0)
  const allLabels = expandCopies(rows)
  const preview = allLabels.slice(0, PREVIEW)
  const pages = mode === 'a4_sheet' ? Math.ceil(total / PER_SHEET) : total

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button asChild variant="ghost" size="icon" aria-label="Back to products">
            <Link to="/products">
              <ArrowLeft className="size-5" />
            </Link>
          </Button>
          <div>
            <p className="text-sm font-semibold text-accent-text">Products</p>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Print labels</h1>
          </div>
        </div>
        <Button onClick={() => window.print()} disabled={total === 0}>
          <Printer className="size-4" aria-hidden /> Print {total} label{total === 1 ? '' : 's'}
        </Button>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1fr_minmax(0,22rem)]">
        <Card className="space-y-4 p-4 sm:p-5">
          <ItemSearch onPick={(row) => load({ lines: [{ variant: row.id }] })} />
          {sheet.error && (
            <p
              role="alert"
              className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon"
            >
              {errorMessage(sheet.error)}
            </p>
          )}
          {sheet.isPending && rows.length === 0 ? (
            <Spinner />
          ) : rows.length === 0 ? (
            <EmptyState
              icon={<Tags className="size-8" />}
              title="No items yet"
              description="Scan or search items above, or open this screen from a product or after receiving stock."
            />
          ) : (
            <ul className="divide-y divide-line rounded-xl border border-line">
              {rows.map((row) => (
                <li key={row.variant} className="flex items-center gap-3 p-3">
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold">
                      {row.product_name} <span className="font-normal text-muted">{variantLabel(row)}</span>
                    </p>
                    <p className="text-xs text-muted">
                      <span className="font-mono">{row.barcode}</span> · {formatMoney(row.price)}
                      {row.allow_decimal ? `/${row.unit}` : ''} · stock {formatQty(row.stock, row.unit)}
                    </p>
                  </div>
                  <label className="flex items-center gap-2 text-sm text-muted">
                    <span className="hidden sm:inline">Copies</span>
                    <input
                      aria-label={`Copies of ${row.barcode}`}
                      inputMode="numeric"
                      value={String(row.copies)}
                      onChange={(e) => setCopies(row.variant, e.target.value)}
                      onFocus={(e) => e.target.select()}
                      className="num h-10 w-20 rounded-lg border border-line bg-surface px-2 text-right font-semibold text-text outline-none focus:border-thread"
                    />
                  </label>
                  <button
                    type="button"
                    aria-label={`Remove ${row.barcode}`}
                    onClick={() => setRows(rows.filter((r) => r.variant !== row.variant))}
                    className="grid size-10 place-items-center rounded-lg text-muted hover:bg-maroon-light hover:text-maroon"
                  >
                    <Trash2 className="size-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
          {rows.length > 0 && (
            <p className="text-sm text-muted">
              Pieces start with one label per piece in stock; meter/yard items start with one label per roll.
              0 skips the item.
            </p>
          )}
        </Card>

        <div className="space-y-4">
          <Card className="space-y-3 p-4 sm:p-5">
            <Select
              label="Print on"
              value={mode}
              onChange={(e) => setMode(e.target.value as LabelMode)}
              options={MODE_OPTIONS}
            />
            <p className="text-sm text-muted">
              {total} label{total === 1 ? '' : 's'} · {pages} page{pages === 1 ? '' : 's'}
            </p>
            <p className="text-xs text-muted">
              {mode === 'a4_sheet'
                ? 'Use A4 sticker sheets with 24 labels (3 × 8, 63.5 × 33.9 mm). In the print window choose scale 100% (Actual size).'
                : 'Set the printer paper size to 38 × 25 mm and scale to 100% (Actual size).'}
            </p>
          </Card>

          {preview.length > 0 && (
            <Card className="p-4 sm:p-5">
              <p className="mb-3 text-sm font-semibold">
                Preview
                {allLabels.length > PREVIEW && (
                  <span className="font-normal text-muted">
                    {' '}
                    · first {PREVIEW} of {allLabels.length}
                  </span>
                )}
              </p>
              <div className="flex flex-wrap gap-2 rounded-xl bg-surface-2 p-3">
                {preview.map((row, i) => (
                  <div key={i} className="shadow-sm ring-1 ring-line">
                    <LabelCard row={row} store={storeName} mode={mode} />
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>

      <PrintSheet rows={rows} store={storeName} mode={mode} />
    </div>
  )
}
