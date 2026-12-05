import { ArrowLeft, Layers, Lock, Pencil, Plus, Save, Tags } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import {
  Badge,
  Button,
  EmptyState,
  Input,
  Modal,
  MoneyInput,
  QtyInput,
  Select,
  Spinner,
  Switch,
  Table,
  TBody,
  TD,
  TH,
  THead,
  TR,
  toast,
} from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { cn } from '@/lib/cn'
import { errorMessage, fieldError } from '@/lib/errors'
import { formatMoney, formatQty } from '@/lib/money'
import { variantLabel, type Product, type Variant } from '@/lib/types'
import {
  useAddVariants,
  useBrands,
  useCategories,
  useColors,
  useProduct,
  useSizeSets,
  useUnits,
  useUpdateProduct,
  useUpdateVariant,
} from '../api'
import { Section } from '../components/Section'
import { ColorPicker, SizePicker } from '../components/SizeColorPicker'
import { VariantGrid } from '../components/VariantGrid'
import { GENDER_OPTIONS, materialField } from '../constants'
import { gridToRows, type Cells } from '../grid'

function DetailsForm({ product }: { product: Product }) {
  const me = useCurrentUser()
  const material = materialField(me.store.store_type)
  const allowCost = me.permissions.can_see_cost
  const units = useUnits()
  const categories = useCategories()
  const brands = useBrands()
  const save = useUpdateProduct()
  const [form, setForm] = useState({
    name: product.name,
    article_no: product.article_no,
    category: product.category ? String(product.category.id) : '',
    brand: product.brand ? String(product.brand.id) : '',
    unit: String(product.unit.id),
    gender: product.gender,
    fabric: product.fabric,
    season: product.season,
    sale_price: product.sale_price,
    cost_price: product.cost_price ?? '',
    is_active: product.is_active,
  })
  const set = <K extends keyof typeof form>(key: K, value: (typeof form)[K]) =>
    setForm({ ...form, [key]: value })

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate(
      {
        id: product.id,
        name: form.name,
        article_no: form.article_no,
        category: form.category ? Number(form.category) : null,
        brand: form.brand ? Number(form.brand) : null,
        unit: Number(form.unit),
        gender: form.gender,
        fabric: form.fabric,
        season: form.season,
        sale_price: form.sale_price,
        ...(allowCost ? { cost_price: form.cost_price || null } : {}),
        is_active: form.is_active,
      },
      {
        onSuccess: () => toast('Product saved. Stock was not changed.'),
        onError: (err) => toast(errorMessage(err), 'error'),
      },
    )
  }
  const err = (f: string) => fieldError(save.error, f)

  return (
    <form onSubmit={onSubmit}>
      <Section title="Details" description="Changing details or prices never changes stock.">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Input
            label="Product name"
            className="sm:col-span-2"
            value={form.name}
            onChange={(e) => set('name', e.target.value)}
            error={err('name')}
          />
          <Input
            label="Article no."
            value={form.article_no}
            onChange={(e) => set('article_no', e.target.value.toUpperCase())}
            error={err('article_no')}
            hint="SKUs keep their old text; edit them below if needed."
          />
          <Select
            label="Category"
            value={form.category}
            onChange={(e) => set('category', e.target.value)}
            options={[
              { value: '', label: '—' },
              ...(categories.data ?? []).map((c) => ({ value: String(c.id), label: c.name })),
            ]}
          />
          <Select
            label="Brand"
            value={form.brand}
            onChange={(e) => set('brand', e.target.value)}
            options={[
              { value: '', label: '—' },
              ...(brands.data ?? []).map((b) => ({ value: String(b.id), label: b.name })),
            ]}
          />
          <Select
            label="Unit"
            value={form.unit}
            disabled={product.unit_locked}
            onChange={(e) => set('unit', e.target.value)}
            error={err('unit')}
            hint={product.unit_locked ? 'Locked: this product has stock history.' : undefined}
            options={(units.data ?? [{ ...product.unit, is_active: true }]).map((u) => ({
              value: String(u.id),
              label: `${u.name} (${u.short_name})`,
            }))}
          />
          <Select
            label="For"
            value={form.gender}
            onChange={(e) => set('gender', e.target.value as typeof form.gender)}
            options={GENDER_OPTIONS}
          />
          <Input
            label={material.label}
            placeholder={material.placeholder}
            value={form.fabric}
            onChange={(e) => set('fabric', e.target.value)}
          />
          <Input label="Season" value={form.season} onChange={(e) => set('season', e.target.value)} />
          <MoneyInput
            label="Base sale price"
            value={form.sale_price}
            onValueChange={(v) => set('sale_price', v)}
            error={err('sale_price')}
            hint="Variants without their own price follow this."
          />
          {allowCost && (
            <MoneyInput
              label="Base cost price"
              value={form.cost_price}
              onValueChange={(v) => set('cost_price', v)}
              hint="Leave empty if not known yet."
            />
          )}
        </div>
        <Switch
          className="mt-2"
          label="Product is on sale"
          description="Turn off to hide it from billing. History stays."
          checked={form.is_active}
          onCheckedChange={(v) => set('is_active', v)}
        />
        <div className="mt-4 flex justify-end">
          <Button type="submit" loading={save.isPending}>
            {!save.isPending && <Save className="size-4" aria-hidden />} Save details
          </Button>
        </div>
      </Section>
    </form>
  )
}

function VariantForm({
  product,
  variant,
  onClose,
}: {
  product: Product
  variant: Variant
  onClose: () => void
}) {
  const me = useCurrentUser()
  const allowCost = me.permissions.can_see_cost
  const save = useUpdateVariant(product.id)
  const [form, setForm] = useState({
    sku: variant.sku,
    barcode: variant.barcode,
    sale_price: variant.sale_price ?? '',
    cost_price: variant.cost_price ?? '',
    low_stock_level: variant.low_stock_level.replace(/\.?0+$/, ''),
    is_active: variant.is_active,
  })
  const set = <K extends keyof typeof form>(key: K, value: (typeof form)[K]) =>
    setForm({ ...form, [key]: value })
  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate(
      {
        id: variant.id,
        sku: form.sku,
        barcode: form.barcode,
        sale_price: form.sale_price || null,
        ...(allowCost ? { cost_price: form.cost_price || null } : {}),
        low_stock_level: form.low_stock_level || '0',
        is_active: form.is_active,
      },
      {
        onSuccess: () => {
          toast('Variant saved.')
          onClose()
        },
      },
    )
  }
  const err = (f: string) => fieldError(save.error, f)
  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label="SKU"
          value={form.sku}
          onChange={(e) => set('sku', e.target.value.toUpperCase())}
          error={err('sku')}
        />
        <Input
          label="Barcode"
          value={form.barcode}
          onChange={(e) => set('barcode', e.target.value)}
          error={err('barcode')}
        />
        <MoneyInput
          label="Own price"
          value={form.sale_price}
          onValueChange={(v) => set('sale_price', v)}
          placeholder={product.sale_price}
          hint={`Empty = base price ${formatMoney(product.sale_price)}`}
        />
        {allowCost && (
          <MoneyInput
            label="Own cost"
            value={form.cost_price}
            onValueChange={(v) => set('cost_price', v)}
            placeholder={product.cost_price ?? ''}
            hint="Empty = base cost"
          />
        )}
        <QtyInput
          label="Low stock alert at"
          unit={product.unit.short_name}
          allowDecimal={product.unit.allow_decimal}
          value={form.low_stock_level}
          onValueChange={(v) => set('low_stock_level', v)}
        />
      </div>
      <Switch label="On sale" checked={form.is_active} onCheckedChange={(v) => set('is_active', v)} />
      {save.error && !err('sku') && !err('barcode') && (
        <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" loading={save.isPending}>
          Save
        </Button>
      </div>
    </form>
  )
}

function AddVariantsForm({ product, onClose }: { product: Product; onClose: () => void }) {
  const me = useCurrentUser()
  const allowCost = me.permissions.can_see_cost
  const sizeSets = useSizeSets()
  const colorsList = useColors()
  const add = useAddVariants()
  const [setId, setSetId] = useState('')
  const [sizes, setSizes] = useState<string[]>([])
  const [colors, setColors] = useState<string[]>([])
  const [cells, setCells] = useState<Cells>({})
  const [error, setError] = useState<string | null>(null)
  const sizeLabel = product.unit.allow_decimal ? 'Width (Arz)' : 'Size'

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    const grid = gridToRows(sizes, colors, cells, { allowCost, allowDecimal: product.unit.allow_decimal })
    if (grid.error) return setError(grid.error)
    add.mutate(
      { id: product.id, variants: grid.rows },
      {
        onSuccess: () => {
          toast(`${grid.rows.length} variant(s) added.`)
          onClose()
        },
        onError: (err) => setError(errorMessage(err)),
      },
    )
  }

  return (
    <form onSubmit={onSubmit} className="space-y-5">
      <p className="text-sm text-muted">
        Existing: {product.variants.map(variantLabel).join(', ')}. Opening stock goes to the current branch.
      </p>
      <div className="grid gap-5 md:grid-cols-2">
        <SizePicker
          label={sizeLabel}
          sizeSets={sizeSets.data ?? []}
          setId={setId}
          onSetChange={(id) => {
            setSetId(id)
            setSizes([])
          }}
          value={sizes}
          onChange={setSizes}
        />
        <ColorPicker colors={colorsList.data ?? []} value={colors} onChange={setColors} />
      </div>
      <VariantGrid
        sizes={sizes}
        colors={colors}
        cells={cells}
        onChange={setCells}
        basePrice={product.sale_price}
        baseCost={product.cost_price ?? ''}
        allowCost={allowCost}
        allowDecimal={product.unit.allow_decimal}
        unit={product.unit.short_name}
        sizeLabel={sizeLabel}
      />
      {error && (
        <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" loading={add.isPending}>
          Add variants
        </Button>
      </div>
    </form>
  )
}

export default function ProductEditPage() {
  const { id } = useParams()
  const me = useCurrentUser()
  const product = useProduct(Number(id))
  const [editing, setEditing] = useState<Variant | null>(null)
  const [adding, setAdding] = useState(false)

  if (product.isPending) return <Spinner />
  if (product.isError || !product.data) {
    return <EmptyState title="Product not found" action={<Link to="/products">Back to products</Link>} />
  }
  const p = product.data
  const unit = p.unit.short_name

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Button asChild variant="ghost" size="icon" aria-label="Back to products">
          <Link to="/products">
            <ArrowLeft className="size-5" />
          </Link>
        </Button>
        <div className="flex-1">
          <p className="font-mono text-sm font-semibold text-accent-text">{p.article_no}</p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">{p.name}</h1>
        </div>
        <div className="flex gap-2">
          {!p.is_active && <Badge>Off</Badge>}
          {p.unit_locked && (
            <Badge>
              <Lock className="size-3" aria-hidden /> {p.unit.name}
            </Badge>
          )}
        </div>
      </div>

      <DetailsForm key={p.id + p.sale_price + String(p.cost_price) + p.name} product={p} />

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold">Variants</h2>
            <p className="text-sm text-muted">
              Stock shown for the current branch. Total {formatQty(p.total_stock, unit)}.
            </p>
          </div>
          <div className="flex gap-2">
            <Button asChild variant="secondary">
              <Link to={`/stock?product=${p.id}`}>
                <Layers className="size-4" aria-hidden /> Stock actions
              </Link>
            </Button>
            <Button asChild variant="secondary">
              <Link to={`/products/labels?product=${p.id}`}>
                <Tags className="size-4" aria-hidden /> Print labels
              </Link>
            </Button>
            <Button onClick={() => setAdding(true)}>
              <Plus className="size-4" aria-hidden /> Add sizes / colors
            </Button>
          </div>
        </div>
        <Table>
          <THead>
            <tr>
              <TH>{p.unit.allow_decimal ? 'Width / Color' : 'Size / Color'}</TH>
              <TH>SKU</TH>
              <TH className="hidden md:table-cell">Barcode</TH>
              <TH numeric>Price</TH>
              {me.permissions.can_see_cost && (
                <TH numeric className="hidden sm:table-cell">
                  Cost
                </TH>
              )}
              <TH numeric>Stock</TH>
              <TH className="w-12">
                <span className="sr-only">Edit</span>
              </TH>
            </tr>
          </THead>
          <TBody>
            {p.variants.map((v) => {
              const low = Number(v.stock) <= Number(v.low_stock_level)
              return (
                <TR key={v.id} className={cn(!v.is_active && 'opacity-50')}>
                  <TD className="font-semibold">{variantLabel(v)}</TD>
                  <TD className="font-mono text-xs">{v.sku}</TD>
                  <TD className="hidden font-mono text-xs text-muted md:table-cell">{v.barcode}</TD>
                  <TD numeric>
                    {formatMoney(v.price)}
                    {v.sale_price && <span className="ml-1 text-xs text-accent-text">own</span>}
                  </TD>
                  {me.permissions.can_see_cost && (
                    <TD numeric className="hidden sm:table-cell">
                      {v.effective_cost ? (
                        formatMoney(v.effective_cost)
                      ) : (
                        <Badge tone="partial">Missing</Badge>
                      )}
                    </TD>
                  )}
                  <TD numeric className={cn(low && 'text-maroon dark:text-red-300')}>
                    {formatQty(v.stock, unit)}
                  </TD>
                  <TD>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Edit ${variantLabel(v)}`}
                      onClick={() => setEditing(v)}
                    >
                      <Pencil className="size-4" />
                    </Button>
                  </TD>
                </TR>
              )
            })}
          </TBody>
        </Table>
      </section>

      <Modal
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing ? `Edit ${variantLabel(editing)}` : ''}
      >
        {editing && <VariantForm product={p} variant={editing} onClose={() => setEditing(null)} />}
      </Modal>
      <Modal open={adding} onOpenChange={setAdding} title="Add sizes / colors" className="sm:max-w-3xl">
        {adding && <AddVariantsForm product={p} onClose={() => setAdding(false)} />}
      </Modal>
    </div>
  )
}
