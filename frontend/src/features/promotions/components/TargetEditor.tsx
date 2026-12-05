import { Plus, Search, X } from 'lucide-react'
import { useState } from 'react'
import { Button, Input, Select } from '@/components/ui'
import { useBrands, useCategories, useColors, useProducts } from '@/features/catalog/api'
import { useDebounced } from '@/features/sales/useDebounced'
import { variantLabel, type Product } from '@/lib/types'
import type { TargetInput } from '../api'

/** A target row in the form, with names kept for showing it. */
export type TargetDraft = TargetInput & { label: string }

const EMPTY = { category: '', brand: '', size: '', color: '', variant: '' }

/**
 * Builds one target row at a time. All filled fields must match an item
 * (e.g. product WW-101 + color Orange = only orange WW-101).
 */
export function TargetEditor({
  targets,
  onChange,
  error,
}: {
  targets: TargetDraft[]
  onChange: (targets: TargetDraft[]) => void
  error?: string
}) {
  const categories = useCategories()
  const brands = useBrands()
  const colors = useColors()
  const [row, setRow] = useState(EMPTY)
  const [product, setProduct] = useState<Product | null>(null)
  const [term, setTerm] = useState('')
  const q = useDebounced(term.trim(), 250)
  const products = useProducts({ q, is_active: 'true' })
  const found = q.length >= 2 && !product ? (products.data?.results ?? []).slice(0, 6) : []

  const categoryName = (id: string) => categories.data?.find((c) => String(c.id) === id)?.name ?? ''
  const brandName = (id: string) => brands.data?.find((b) => String(b.id) === id)?.name ?? ''
  const variant = product?.variants.find((v) => String(v.id) === row.variant)
  const empty = !row.category && !row.brand && !product && !row.size.trim() && !row.color.trim()

  const add = () => {
    if (empty) return
    const parts = [
      row.category && categoryName(row.category),
      row.brand && brandName(row.brand),
      product && `${product.article_no} ${product.name}`.trim(),
      variant && variant.sku,
      row.size.trim() && `Size ${row.size.trim()}`,
      row.color.trim(),
    ].filter(Boolean)
    onChange([
      ...targets,
      {
        category: row.category ? Number(row.category) : null,
        brand: row.brand ? Number(row.brand) : null,
        product: product && !variant ? product.id : null,
        variant: variant ? variant.id : null,
        size: row.size.trim(),
        color: row.color.trim(),
        label: parts.join(' · '),
      },
    ])
    setRow(EMPTY)
    setProduct(null)
    setTerm('')
  }

  return (
    <fieldset className="space-y-3">
      <legend className="text-sm font-semibold">Applies to</legend>
      {targets.length > 0 ? (
        <ul className="flex flex-wrap gap-2">
          {targets.map((t, i) => (
            <li
              key={`${t.label}-${i}`}
              className="inline-flex items-center gap-1 rounded-full border border-thread bg-thread-light py-1 pr-1 pl-3 text-sm font-semibold text-thread-dark"
            >
              {t.label}
              <button
                type="button"
                aria-label={`Remove ${t.label}`}
                onClick={() => onChange(targets.filter((_, j) => j !== i))}
                className="grid size-7 place-items-center rounded-full hover:bg-thread/20"
              >
                <X className="size-3.5" />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">
          Nothing yet. Add a category, brand, product, size or color below.
        </p>
      )}

      <div className="space-y-3 rounded-2xl border border-dashed border-line p-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Category"
            value={row.category}
            onChange={(e) => setRow({ ...row, category: e.target.value })}
            options={[
              { value: '', label: 'Any category' },
              ...(categories.data ?? []).map((c) => ({ value: String(c.id), label: c.name })),
            ]}
          />
          <Select
            label="Brand"
            value={row.brand}
            onChange={(e) => setRow({ ...row, brand: e.target.value })}
            options={[
              { value: '', label: 'Any brand' },
              ...(brands.data ?? []).map((b) => ({ value: String(b.id), label: b.name })),
            ]}
          />
        </div>

        {product ? (
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <span className="text-sm font-semibold">Product</span>
              <span className="flex h-11 items-center justify-between gap-2 rounded-xl border border-line bg-surface-2 px-3 text-sm">
                <span className="truncate font-semibold">
                  {product.article_no} {product.name}
                </span>
                <button
                  type="button"
                  aria-label="Clear product"
                  onClick={() => {
                    setProduct(null)
                    setRow({ ...row, variant: '' })
                  }}
                  className="text-muted hover:text-maroon"
                >
                  <X className="size-4" />
                </button>
              </span>
            </div>
            {product.variants.length > 1 && (
              <Select
                label="Only this size + color"
                value={row.variant}
                onChange={(e) => setRow({ ...row, variant: e.target.value })}
                options={[
                  { value: '', label: 'All sizes and colors' },
                  ...product.variants.map((v) => ({
                    value: String(v.id),
                    label: `${variantLabel(v)} · ${v.sku}`,
                  })),
                ]}
              />
            )}
          </div>
        ) : (
          <div className="relative">
            <Input
              label="Product"
              prefix={<Search className="size-4" aria-hidden />}
              placeholder="Article no. or name (optional)"
              value={term}
              onChange={(e) => setTerm(e.target.value)}
              autoComplete="off"
            />
            {found.length > 0 && (
              <ul className="absolute inset-x-0 top-full z-10 mt-1 overflow-hidden rounded-xl border border-line bg-surface shadow-(--shadow-lift)">
                {found.map((p) => (
                  <li key={p.id}>
                    <button
                      type="button"
                      onClick={() => setProduct(p)}
                      className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-surface-2"
                    >
                      <span className="truncate">
                        <span className="font-mono text-xs text-muted">{p.article_no}</span> {p.name}
                      </span>
                      <span className="shrink-0 text-xs text-muted">{p.variants.length} items</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {!variant && (
          <div className="grid gap-3 sm:grid-cols-2">
            <Input
              label="Size"
              placeholder="e.g. L (optional)"
              value={row.size}
              onChange={(e) => setRow({ ...row, size: e.target.value })}
            />
            <Input
              label="Color"
              placeholder="e.g. Orange (optional)"
              list="promo-colors"
              value={row.color}
              onChange={(e) => setRow({ ...row, color: e.target.value })}
            />
            <datalist id="promo-colors">
              {(colors.data ?? []).map((c) => (
                <option key={c.id} value={c.name} />
              ))}
            </datalist>
          </div>
        )}

        <div className="flex justify-end">
          <Button type="button" variant="secondary" size="sm" onClick={add} disabled={empty}>
            <Plus className="size-4" aria-hidden /> Add to promotion
          </Button>
        </div>
      </div>
      {error && <p className="text-sm text-maroon dark:text-red-300">{error}</p>}
    </fieldset>
  )
}
