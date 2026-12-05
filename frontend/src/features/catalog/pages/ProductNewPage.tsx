import { ArrowLeft, Save } from 'lucide-react'
import { useMemo, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { Button, Input, MoneyInput, Select, Spinner, toast } from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { errorMessage, fieldError } from '@/lib/errors'
import { formatMoney } from '@/lib/money'
import { useBrands, useCategories, useColors, useCreateProduct, useSizeSets, useUnits } from '../api'
import { Section } from '../components/Section'
import { ColorPicker, SizePicker } from '../components/SizeColorPicker'
import { GENDER_OPTIONS, materialField } from '../constants'
import { VariantGrid } from '../components/VariantGrid'
import { gridToRows, type Cells } from '../grid'

export default function ProductNewPage() {
  const me = useCurrentUser()
  const material = materialField(me.store.store_type)
  const navigate = useNavigate()
  const allowCost = me.permissions.can_see_cost
  const units = useUnits()
  const sizeSets = useSizeSets()
  const colorsList = useColors()
  const categories = useCategories()
  const brands = useBrands()
  const create = useCreateProduct()

  const [name, setName] = useState('')
  const [article, setArticle] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [brandId, setBrandId] = useState('')
  const [unitId, setUnitId] = useState('')
  const [gender, setGender] = useState('')
  const [fabric, setFabric] = useState('')
  const [season, setSeason] = useState('')
  const [price, setPrice] = useState('')
  const [cost, setCost] = useState('')
  const [setId, setSetId] = useState('')
  const [sizes, setSizes] = useState<string[]>([])
  const [colors, setColors] = useState<string[]>([])
  const [cells, setCells] = useState<Cells>({})
  const [formError, setFormError] = useState<string | null>(null)

  const unitList = useMemo(() => (units.data ?? []).filter((u) => u.is_active), [units.data])
  const unit = unitList.find((u) => String(u.id) === unitId) ?? unitList.find((u) => u.short_name === 'pc')
  const sizeLabel = unit?.allow_decimal ? 'Width (Arz)' : 'Size'

  if (units.isPending || sizeSets.isPending) return <Spinner />

  const chooseCategory = (id: string) => {
    setCategoryId(id)
    const category = categories.data?.find((c) => String(c.id) === id)
    if (category?.default_unit) setUnitId(String(category.default_unit))
    if (category?.default_size_set) {
      setSetId(String(category.default_size_set))
      setSizes([])
    }
  }

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    setFormError(null)
    if (!name.trim()) return setFormError('Enter the product name.')
    if (!price) return setFormError('Enter the sale price.')
    if (!unit) return setFormError('Choose a unit.')
    const grid = gridToRows(sizes, colors, cells, { allowCost, allowDecimal: unit.allow_decimal })
    if (grid.error) return setFormError(grid.error)
    create.mutate(
      {
        name: name.trim(),
        article_no: article.trim(),
        category: categoryId ? Number(categoryId) : null,
        brand: brandId ? Number(brandId) : null,
        unit: unit.id,
        gender,
        fabric,
        season,
        sale_price: price,
        cost_price: allowCost && cost ? cost : null,
        variants: grid.rows,
      },
      {
        onSuccess: (product) => {
          toast(`${product.article_no} saved with ${product.variants.length} variant(s).`)
          navigate(`/products/${product.id}`, { replace: true })
        },
        onError: (err) => setFormError(errorMessage(err)),
      },
    )
  }

  const err = (f: string) => fieldError(create.error, f)

  return (
    <form onSubmit={onSubmit} className="mx-auto max-w-5xl space-y-5 pb-24" noValidate>
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost" size="icon" aria-label="Back to products">
          <Link to="/products">
            <ArrowLeft className="size-5" />
          </Link>
        </Button>
        <div>
          <p className="text-sm font-semibold text-accent-text">Products</p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">New product</h1>
        </div>
      </div>

      <Section title="Details">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Input
            label="Product name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            error={err('name')}
            autoFocus
            className="sm:col-span-2"
          />
          <Input
            label="Article no."
            placeholder="Leave empty to auto-number"
            value={article}
            onChange={(e) => setArticle(e.target.value.toUpperCase())}
            error={err('article_no')}
          />
          <Select
            label="Category"
            value={categoryId}
            onChange={(e) => chooseCategory(e.target.value)}
            options={[
              { value: '', label: '—' },
              ...(categories.data ?? [])
                .filter((c) => c.is_active)
                .map((c) => ({ value: String(c.id), label: c.name })),
            ]}
          />
          <Select
            label="Brand"
            value={brandId}
            onChange={(e) => setBrandId(e.target.value)}
            options={[
              { value: '', label: '—' },
              ...(brands.data ?? [])
                .filter((b) => b.is_active)
                .map((b) => ({ value: String(b.id), label: b.name })),
            ]}
          />
          <Select
            label="Unit"
            value={unit ? String(unit.id) : ''}
            onChange={(e) => setUnitId(e.target.value)}
            error={err('unit')}
            hint={unit?.allow_decimal ? 'Fabric: quantities like 2.5' : 'Whole pieces only'}
            options={unitList.map((u) => ({ value: String(u.id), label: `${u.name} (${u.short_name})` }))}
          />
          <Select
            label="For"
            value={gender}
            onChange={(e) => setGender(e.target.value)}
            options={GENDER_OPTIONS}
          />
          <Input
            label={material.label}
            placeholder={material.placeholder}
            value={fabric}
            onChange={(e) => setFabric(e.target.value)}
          />
          <Input
            label="Season"
            placeholder="e.g. Summer 2026"
            value={season}
            onChange={(e) => setSeason(e.target.value)}
          />
        </div>
      </Section>

      <Section
        title="Price"
        description={
          unit?.allow_decimal ? `Price per ${unit.short_name}.` : 'Base price for every size and color.'
        }
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <MoneyInput label="Sale price" value={price} onValueChange={setPrice} error={err('sale_price')} />
          {allowCost && (
            <MoneyInput
              label="Cost price (optional)"
              value={cost}
              onValueChange={setCost}
              hint="Never shown to cashiers."
            />
          )}
        </div>
      </Section>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section
          title={unit?.allow_decimal ? 'Widths (Arz)' : 'Sizes'}
          description="Choose only what you have."
        >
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
        </Section>
        <Section title="Colors" description="New colors are saved for next time.">
          <ColorPicker colors={colorsList.data ?? []} value={colors} onChange={setColors} />
        </Section>
      </div>

      <Section
        title="Stock and prices per variant"
        description={
          sizes.length || colors.length
            ? `${Math.max(sizes.length, 1) * Math.max(colors.length, 1)} combinations. Base price ${price ? formatMoney(price) : '—'}.`
            : 'No sizes or colors: this product is sold as one item.'
        }
      >
        <VariantGrid
          sizes={sizes}
          colors={colors}
          cells={cells}
          onChange={setCells}
          basePrice={price}
          baseCost={cost}
          allowCost={allowCost}
          allowDecimal={unit?.allow_decimal ?? false}
          unit={unit?.short_name ?? ''}
          sizeLabel={sizeLabel}
        />
      </Section>

      {formError && (
        <p role="alert" className="rounded-xl bg-maroon-light px-4 py-3 text-sm font-semibold text-maroon">
          {formError}
        </p>
      )}

      <div className="sticky bottom-20 z-10 flex justify-end md:bottom-4">
        <Button type="submit" size="lg" loading={create.isPending} className="shadow-(--shadow-lift)">
          {!create.isPending && <Save className="size-5" aria-hidden />}
          Save product
        </Button>
      </div>
    </form>
  )
}
