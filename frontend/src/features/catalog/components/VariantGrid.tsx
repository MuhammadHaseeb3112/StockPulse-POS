import { useState } from 'react'
import { Button, Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui'
import { cn } from '@/lib/cn'
import { normalizeDecimalInput } from '@/lib/money'
import { axes, cellKey, EMPTY_CELL, fillCells, type Cell, type Cells } from '../grid'

type Props = {
  sizes: string[]
  colors: string[]
  cells: Cells
  onChange: (cells: Cells) => void
  basePrice: string
  baseCost: string
  allowCost: boolean
  allowDecimal: boolean
  unit: string
  sizeLabel: string
}

const TABS: { field: keyof Cell; label: string }[] = [
  { field: 'qty', label: 'Quantity' },
  { field: 'price', label: 'Price' },
  { field: 'cost', label: 'Cost' },
]

function allowed(field: keyof Cell, raw: string, allowDecimal: boolean) {
  if (raw === '') return true
  const places = field === 'qty' ? (allowDecimal ? 3 : 0) : 2
  return normalizeDecimalInput(raw, places) !== null || (places > 0 && /^\d+\.$/.test(raw))
}

/** Sizes × colors grid with Quantity / Price / Cost tabs. Becomes cards on phones. */
export function VariantGrid(props: Props) {
  const { sizes, colors, cells, onChange, basePrice, baseCost, allowCost, allowDecimal, unit, sizeLabel } =
    props
  const [tab, setTab] = useState<keyof Cell>('qty')
  const [fill, setFill] = useState('')
  const { rows, cols } = axes(sizes, colors)
  const tabs = TABS.filter((t) => t.field !== 'cost' || allowCost)

  const setCell = (size: string, color: string, field: keyof Cell, value: string) => {
    if (!allowed(field, value, allowDecimal)) return
    const key = cellKey(size, color)
    onChange({ ...cells, [key]: { ...(cells[key] ?? EMPTY_CELL), [field]: value } })
  }

  const placeholder = (field: keyof Cell) =>
    field === 'price' ? basePrice : field === 'cost' ? baseCost : ''
  const applyFill = (only?: { size?: string; color?: string }) => {
    if (!allowed(tab, fill, allowDecimal)) return
    onChange(fillCells(cells, sizes, colors, tab, fill, only))
  }

  const input = (size: string, color: string, field: keyof Cell) => {
    const value = cells[cellKey(size, color)]?.[field] ?? ''
    const base = placeholder(field)
    const changed = field !== 'qty' && value !== '' && value !== base
    const label = `${field === 'qty' ? 'Quantity' : field === 'price' ? 'Price' : 'Cost'} ${[size, color]
      .filter(Boolean)
      .join(' ')}`.trim()
    return (
      <input
        aria-label={label}
        inputMode={field === 'qty' && !allowDecimal ? 'numeric' : 'decimal'}
        autoComplete="off"
        value={value}
        placeholder={base}
        onChange={(e) => setCell(size, color, field, e.target.value.replace(/,/g, ''))}
        className={cn(
          'num h-10 w-full min-w-20 rounded-lg border bg-surface px-2 text-right text-sm font-semibold outline-none',
          'placeholder:font-normal placeholder:text-muted/60 focus:border-thread focus:ring-2 focus:ring-thread/25',
          changed ? 'border-thread bg-thread-light/60 dark:bg-thread/15' : 'border-line',
        )}
      />
    )
  }

  const hint =
    tab === 'qty'
      ? `Opening stock in ${unit}. Leave a cell empty to skip that size/color; 0 creates it without stock.`
      : `Empty cells use the base ${tab === 'price' ? 'price' : 'cost'}. Changed cells are highlighted.`

  return (
    <Tabs value={tab} onValueChange={(v) => setTab(v as keyof Cell)}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <TabsList>
          {tabs.map((t) => (
            <TabsTrigger key={t.field} value={t.field}>
              {t.label}
            </TabsTrigger>
          ))}
        </TabsList>
        <div className="flex items-center gap-2">
          <input
            aria-label="Value to fill"
            placeholder={tab === 'qty' ? 'Qty' : 'Rs'}
            value={fill}
            inputMode="decimal"
            onChange={(e) => allowed(tab, e.target.value, allowDecimal) && setFill(e.target.value)}
            className="num h-10 w-24 rounded-lg border border-line bg-surface px-2 text-right text-sm outline-none focus:border-thread"
          />
          <Button type="button" variant="secondary" size="sm" onClick={() => applyFill()}>
            Fill all
          </Button>
        </div>
      </div>
      <p className="mt-2 text-sm text-muted">{hint}</p>

      {tabs.map((t) => (
        <TabsContent key={t.field} value={t.field}>
          {/* Desktop / tablet table */}
          <div className="hidden overflow-x-auto rounded-xl border border-line sm:block">
            <table className="w-full border-collapse text-sm">
              <thead className="bg-surface-2">
                <tr>
                  <th className="px-3 py-2 text-left text-xs font-bold tracking-wide text-muted uppercase">
                    {sizes.length ? sizeLabel : ''}
                  </th>
                  {cols.map((color) => (
                    <th key={color || '-'} className="px-2 py-2 text-right">
                      <div className="flex items-center justify-end gap-1">
                        <span className="font-semibold">{color || (colors.length ? '' : 'Quantity')}</span>
                        {cols.length > 1 && (
                          <button
                            type="button"
                            title={`Fill column ${color}`}
                            className="rounded px-1 text-xs text-accent-text hover:underline"
                            onClick={() => applyFill({ color })}
                          >
                            fill
                          </button>
                        )}
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map((size) => (
                  <tr key={size || '-'}>
                    <th className="px-3 py-2 text-left whitespace-nowrap">
                      <span className="font-semibold">{size || (sizes.length ? '' : '—')}</span>
                      {rows.length > 1 && (
                        <button
                          type="button"
                          title={`Fill row ${size}`}
                          className="ml-2 rounded px-1 text-xs font-normal text-accent-text hover:underline"
                          onClick={() => applyFill({ size })}
                        >
                          fill
                        </button>
                      )}
                    </th>
                    {cols.map((color) => (
                      <td key={color || '-'} className="px-2 py-1.5">
                        {input(size, color, t.field)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Phone: one card per size + color */}
          <div className="grid gap-2 sm:hidden">
            {rows.flatMap((size) =>
              cols.map((color) => (
                <div
                  key={cellKey(size, color)}
                  className="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3"
                >
                  <span className="font-semibold">
                    {[size, color].filter(Boolean).join(' / ') || 'This product'}
                  </span>
                  <div className="w-28">{input(size, color, t.field)}</div>
                </div>
              )),
            )}
          </div>
        </TabsContent>
      ))}
    </Tabs>
  )
}
