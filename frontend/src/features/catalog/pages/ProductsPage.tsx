import {
  ChevronDown,
  ChevronRight,
  Package,
  Pencil,
  Plus,
  Search,
  SlidersHorizontal,
  Tags,
} from 'lucide-react'
import { Fragment, useState } from 'react'
import { Link } from 'react-router'
import { Badge, Button, Card, EmptyState, Input, Select, Spinner } from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { cn } from '@/lib/cn'
import { formatMoney, formatQty } from '@/lib/money'
import { variantLabel, type Product } from '@/lib/types'
import { useBrands, useCategories, useProducts, type ProductFilters } from '../api'

function priceRange(product: Product) {
  return product.price_min === product.price_max
    ? formatMoney(product.price_min)
    : `${formatMoney(product.price_min)} – ${formatMoney(product.price_max).replace('Rs ', '')}`
}

function isLow(stock: string, level: string) {
  return Number(stock) <= Number(level)
}

function FilterChip({ on, onClick, children }: { on: boolean; onClick: () => void; children: string }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={cn(
        'h-10 rounded-full border px-4 text-sm font-semibold whitespace-nowrap transition-colors',
        on
          ? 'border-thread bg-thread-light text-thread-dark'
          : 'border-line bg-surface text-muted hover:bg-surface-2',
      )}
    >
      {children}
    </button>
  )
}

function VariantsTable({ product }: { product: Product }) {
  const unit = product.unit.short_name
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="text-left text-xs font-bold tracking-wide text-muted uppercase">
          <tr>
            <th className="px-3 py-2">{product.unit.allow_decimal ? 'Width / Color' : 'Size / Color'}</th>
            <th className="px-3 py-2">SKU</th>
            <th className="hidden px-3 py-2 lg:table-cell">Barcode</th>
            <th className="px-3 py-2 text-right">Price</th>
            <th className="px-3 py-2 text-right">Stock</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {product.variants.map((v) => (
            <tr key={v.id} className={cn(!v.is_active && 'opacity-50')}>
              <td className="px-3 py-2 font-semibold">{variantLabel(v)}</td>
              <td className="px-3 py-2 font-mono text-xs">{v.sku}</td>
              <td className="hidden px-3 py-2 font-mono text-xs text-muted lg:table-cell">{v.barcode}</td>
              <td className="num px-3 py-2 text-right">{formatMoney(v.price)}</td>
              <td
                className={cn(
                  'num px-3 py-2 text-right font-semibold',
                  isLow(v.stock, v.low_stock_level) && 'text-maroon dark:text-red-300',
                )}
              >
                {formatQty(v.stock, unit)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function ProductsPage() {
  const me = useCurrentUser()
  const [filters, setFilters] = useState<ProductFilters>({ is_active: 'true', page: 1 })
  const [search, setSearch] = useState('')
  const [open, setOpen] = useState<Set<number>>(new Set())
  const categories = useCategories()
  const brands = useBrands()
  const products = useProducts({ ...filters, q: search.trim() || undefined })

  const update = (patch: Partial<ProductFilters>) => setFilters((f) => ({ ...f, ...patch, page: 1 }))
  const toggle = (id: number) =>
    setOpen((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  const data = products.data
  const rows = data?.results ?? []
  const pageCount = data ? Math.max(1, Math.ceil(data.count / 50)) : 1

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-accent-text">{me.store.name}</p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Products</h1>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="secondary">
            <Link to="/products/labels">
              <Tags className="size-4" aria-hidden /> Labels
            </Link>
          </Button>
          <Button asChild variant="secondary">
            <Link to="/products/setup">
              <SlidersHorizontal className="size-4" aria-hidden /> Setup
            </Link>
          </Button>
          <Button asChild>
            <Link to="/products/new">
              <Plus className="size-4" aria-hidden /> New product
            </Link>
          </Button>
        </div>
      </div>

      <div className="space-y-3">
        <div className="flex flex-wrap gap-3">
          <Input
            className="min-w-56 flex-1"
            placeholder="Search name, article, SKU or scan barcode"
            prefix={<Search className="size-4" aria-hidden />}
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setFilters((f) => ({ ...f, page: 1 }))
            }}
            aria-label="Search products"
          />
          <Select
            aria-label="Category"
            value={filters.category ?? ''}
            onChange={(e) => update({ category: e.target.value || undefined })}
            options={[
              { value: '', label: 'All categories' },
              ...(categories.data ?? []).map((c) => ({ value: String(c.id), label: c.name })),
            ]}
          />
          <Select
            aria-label="Brand"
            value={filters.brand ?? ''}
            onChange={(e) => update({ brand: e.target.value || undefined })}
            options={[
              { value: '', label: 'All brands' },
              ...(brands.data ?? []).map((b) => ({ value: String(b.id), label: b.name })),
            ]}
          />
        </div>
        <div className="-mx-4 flex gap-2 overflow-x-auto px-4 md:mx-0 md:px-0">
          <FilterChip on={!!filters.low_stock} onClick={() => update({ low_stock: !filters.low_stock })}>
            Low stock
          </FilterChip>
          {me.permissions.can_see_cost && (
            <FilterChip
              on={!!filters.cost_missing}
              onClick={() => update({ cost_missing: !filters.cost_missing })}
            >
              Cost missing
            </FilterChip>
          )}
          <FilterChip
            on={filters.is_active === 'false'}
            onClick={() => update({ is_active: filters.is_active === 'false' ? 'true' : 'false' })}
          >
            Turned off
          </FilterChip>
        </div>
      </div>

      {products.isPending ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<Package className="size-8" />}
          title={search || filters.low_stock || filters.cost_missing ? 'Nothing matches' : 'No products yet'}
          description="Add your first article with its sizes and colors. Opening stock goes to the current branch."
          action={
            <Button asChild>
              <Link to="/products/new">
                <Plus className="size-4" aria-hidden /> New product
              </Link>
            </Button>
          }
        />
      ) : (
        <>
          {/* Desktop / tablet */}
          <div className="hidden overflow-hidden rounded-(--radius-card) border border-line bg-surface md:block">
            <table className="w-full text-sm">
              <thead className="bg-surface-2 text-left text-xs font-bold tracking-wide text-muted uppercase">
                <tr>
                  <th className="w-10 px-3 py-3">
                    <span className="sr-only">Expand</span>
                  </th>
                  <th className="px-3 py-3">Article</th>
                  <th className="px-3 py-3">Name</th>
                  <th className="hidden px-3 py-3 lg:table-cell">Category</th>
                  <th className="px-3 py-3 text-right">Variants</th>
                  <th className="px-3 py-3 text-right">Stock</th>
                  <th className="px-3 py-3 text-right">Price</th>
                  <th className="w-24 px-3 py-3">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map((product) => {
                  const expanded = open.has(product.id)
                  return (
                    <Fragment key={product.id}>
                      <tr
                        className={cn(
                          'cursor-pointer hover:bg-surface-2/60',
                          !product.is_active && 'opacity-60',
                        )}
                        onClick={() => toggle(product.id)}
                      >
                        <td className="px-3 py-3 text-muted">
                          <button
                            type="button"
                            aria-expanded={expanded}
                            aria-label={`${expanded ? 'Hide' : 'Show'} variants of ${product.name}`}
                            onClick={(e) => {
                              e.stopPropagation()
                              toggle(product.id)
                            }}
                            className="grid size-8 place-items-center rounded-lg hover:bg-surface-2"
                          >
                            {expanded ? (
                              <ChevronDown className="size-4" />
                            ) : (
                              <ChevronRight className="size-4" />
                            )}
                          </button>
                        </td>
                        <td className="px-3 py-3 font-mono text-xs font-semibold">{product.article_no}</td>
                        <td className="px-3 py-3">
                          <span className="font-semibold">{product.name}</span>
                          <span className="ml-2 inline-flex gap-1">
                            {!product.is_active && <Badge>Off</Badge>}
                            {product.cost_missing && <Badge tone="partial">No cost</Badge>}
                          </span>
                        </td>
                        <td className="hidden px-3 py-3 text-muted lg:table-cell">
                          {product.category?.name ?? '—'}
                        </td>
                        <td className="num px-3 py-3 text-right">{product.variants.length}</td>
                        <td className="num px-3 py-3 text-right font-semibold">
                          {formatQty(product.total_stock, product.unit.short_name)}
                        </td>
                        <td className="num px-3 py-3 text-right">{priceRange(product)}</td>
                        <td className="px-3 py-3 whitespace-nowrap">
                          <Button
                            asChild
                            variant="ghost"
                            size="icon"
                            aria-label={`Edit ${product.name}`}
                            onClick={(e) => e.stopPropagation()}
                          >
                            <Link to={`/products/${product.id}`}>
                              <Pencil className="size-4" />
                            </Link>
                          </Button>
                          <Button
                            asChild
                            variant="ghost"
                            size="icon"
                            aria-label={`Print labels for ${product.name}`}
                            onClick={(e) => e.stopPropagation()}
                          >
                            <Link to={`/products/labels?product=${product.id}`}>
                              <Tags className="size-4" />
                            </Link>
                          </Button>
                        </td>
                      </tr>
                      {expanded && (
                        <tr className="bg-surface-2/40">
                          <td />
                          <td colSpan={7} className="px-3 pb-3">
                            <VariantsTable product={product} />
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  )
                })}
              </tbody>
            </table>
          </div>

          {/* Phone */}
          <div className="space-y-3 md:hidden">
            {rows.map((product) => (
              <Card key={product.id} className={cn('p-4', !product.is_active && 'opacity-60')}>
                <Link to={`/products/${product.id}`} className="block">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-bold">{product.name}</p>
                      <p className="font-mono text-xs text-muted">{product.article_no}</p>
                    </div>
                    <p className="num text-right font-bold">{priceRange(product)}</p>
                  </div>
                  <div className="mt-2 flex items-center justify-between text-sm text-muted">
                    <span>
                      {product.variants.length} variant{product.variants.length === 1 ? '' : 's'}
                    </span>
                    <span className="num font-semibold text-text">
                      {formatQty(product.total_stock, product.unit.short_name)}
                    </span>
                  </div>
                </Link>
              </Card>
            ))}
          </div>

          {pageCount > 1 && (
            <div className="flex items-center justify-center gap-3">
              <Button
                variant="secondary"
                disabled={(filters.page ?? 1) <= 1}
                onClick={() => setFilters((f) => ({ ...f, page: (f.page ?? 1) - 1 }))}
              >
                Previous
              </Button>
              <span className="text-sm text-muted">
                Page {filters.page ?? 1} of {pageCount}
              </span>
              <Button
                variant="secondary"
                disabled={(filters.page ?? 1) >= pageCount}
                onClick={() => setFilters((f) => ({ ...f, page: (f.page ?? 1) + 1 }))}
              >
                Next
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
