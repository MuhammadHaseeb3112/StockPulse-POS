import { ArrowLeft, Pencil, Plus } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router'
import {
  Badge,
  Button,
  Input,
  Modal,
  Select,
  Spinner,
  Switch,
  Table,
  TBody,
  TD,
  TH,
  THead,
  TR,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
  toast,
} from '@/components/ui'
import { errorMessage, fieldError } from '@/lib/errors'
import type { Brand, Category, SizeSet, Unit } from '@/lib/types'
import {
  useBrands,
  useCategories,
  useColors,
  useSaveSetup,
  useSizeSets,
  useUnits,
  type SetupKind,
} from '../api'

type Editing<T> = T | 'new' | null

function FormShell({
  kind,
  id,
  build,
  children,
  onClose,
  label,
}: {
  kind: SetupKind
  id?: number
  build: () => Record<string, unknown>
  children: (err: (f: string) => string | undefined) => ReactNode
  onClose: () => void
  label: string
}) {
  const save = useSaveSetup(kind)
  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate(
      { id, ...build() },
      {
        onSuccess: () => {
          toast(`${label} saved.`)
          onClose()
        },
      },
    )
  }
  const err = (f: string) => fieldError(save.error, f)
  const general = save.error && !err('name') && !err('values') ? errorMessage(save.error) : null
  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {children(err)}
      {general && (
        <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
          {general}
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

function AddButton({ onClick, children }: { onClick: () => void; children: string }) {
  return (
    <Button onClick={onClick}>
      <Plus className="size-4" aria-hidden /> {children}
    </Button>
  )
}

function EditButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <Button variant="ghost" size="icon" aria-label={`Edit ${label}`} onClick={onClick}>
      <Pencil className="size-4" />
    </Button>
  )
}

function Status({ on }: { on: boolean }) {
  return on ? <Badge tone="paid">On</Badge> : <Badge>Off</Badge>
}

// --------------------------------------------------------------- categories

function CategoryForm({ item, onClose }: { item: Category | null; onClose: () => void }) {
  const units = useUnits()
  const sets = useSizeSets()
  const [name, setName] = useState(item?.name ?? '')
  const [unit, setUnit] = useState(item?.default_unit ? String(item.default_unit) : '')
  const [sizeSet, setSizeSet] = useState(item?.default_size_set ? String(item.default_size_set) : '')
  const [active, setActive] = useState(item?.is_active ?? true)
  return (
    <FormShell
      kind="categories"
      id={item?.id}
      label="Category"
      onClose={onClose}
      build={() => ({
        name,
        default_unit: unit ? Number(unit) : null,
        default_size_set: sizeSet ? Number(sizeSet) : null,
        is_active: active,
      })}
    >
      {(err) => (
        <>
          <Input
            label="Name"
            placeholder="e.g. Shirts, Lawn, Kids"
            value={name}
            onChange={(e) => setName(e.target.value)}
            error={err('name')}
            autoFocus
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <Select
              label="Default unit"
              value={unit}
              onChange={(e) => setUnit(e.target.value)}
              options={[
                { value: '', label: '—' },
                ...(units.data ?? []).map((u) => ({ value: String(u.id), label: u.name })),
              ]}
            />
            <Select
              label="Default sizes"
              value={sizeSet}
              onChange={(e) => setSizeSet(e.target.value)}
              options={[
                { value: '', label: '—' },
                ...(sets.data ?? []).map((s) => ({ value: String(s.id), label: s.name })),
              ]}
            />
          </div>
          <p className="text-sm text-muted">Choosing this category in a new product fills these in.</p>
          {item && <Switch label="In use" checked={active} onCheckedChange={setActive} />}
        </>
      )}
    </FormShell>
  )
}

function CategoriesTab() {
  const categories = useCategories()
  const units = useUnits()
  const sets = useSizeSets()
  const [editing, setEditing] = useState<Editing<Category>>(null)
  const name = (list: { id: number; name: string }[] | undefined, id: number | null) =>
    list?.find((x) => x.id === id)?.name ?? '—'
  if (categories.isPending) return <Spinner />
  return (
    <div className="space-y-3">
      <div className="flex justify-end">
        <AddButton onClick={() => setEditing('new')}>Add category</AddButton>
      </div>
      <Table>
        <THead>
          <tr>
            <TH>Name</TH>
            <TH>Default unit</TH>
            <TH className="hidden sm:table-cell">Default sizes</TH>
            <TH>Status</TH>
            <TH className="w-12">
              <span className="sr-only">Edit</span>
            </TH>
          </tr>
        </THead>
        <TBody>
          {(categories.data ?? []).map((c) => (
            <TR key={c.id}>
              <TD className="font-semibold">{c.name}</TD>
              <TD>{name(units.data, c.default_unit)}</TD>
              <TD className="hidden sm:table-cell">{name(sets.data, c.default_size_set)}</TD>
              <TD>
                <Status on={c.is_active} />
              </TD>
              <TD>
                <EditButton label={c.name} onClick={() => setEditing(c)} />
              </TD>
            </TR>
          ))}
          {categories.data?.length === 0 && (
            <TR>
              <TD colSpan={5} className="text-center text-muted">
                No categories yet.
              </TD>
            </TR>
          )}
        </TBody>
      </Table>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing === 'new' ? 'Add category' : 'Edit category'}
      >
        {editing !== null && (
          <CategoryForm item={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />
        )}
      </Modal>
    </div>
  )
}

// ------------------------------------------------------------------- brands

function BrandsTab() {
  const brands = useBrands()
  const [editing, setEditing] = useState<Editing<Brand>>(null)
  const [name, setName] = useState('')
  const [active, setActive] = useState(true)
  const open = (b: Brand | 'new') => {
    setEditing(b)
    setName(b === 'new' ? '' : b.name)
    setActive(b === 'new' ? true : b.is_active)
  }
  if (brands.isPending) return <Spinner />
  return (
    <div className="space-y-3">
      <div className="flex justify-end">
        <AddButton onClick={() => open('new')}>Add brand</AddButton>
      </div>
      <Table>
        <THead>
          <tr>
            <TH>Name</TH>
            <TH>Status</TH>
            <TH className="w-12">
              <span className="sr-only">Edit</span>
            </TH>
          </tr>
        </THead>
        <TBody>
          {(brands.data ?? []).map((b) => (
            <TR key={b.id}>
              <TD className="font-semibold">{b.name}</TD>
              <TD>
                <Status on={b.is_active} />
              </TD>
              <TD>
                <EditButton label={b.name} onClick={() => open(b)} />
              </TD>
            </TR>
          ))}
          {brands.data?.length === 0 && (
            <TR>
              <TD colSpan={3} className="text-center text-muted">
                No brands yet.
              </TD>
            </TR>
          )}
        </TBody>
      </Table>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing === 'new' ? 'Add brand' : 'Edit brand'}
      >
        {editing !== null && (
          <FormShell
            kind="brands"
            id={editing === 'new' ? undefined : editing.id}
            label="Brand"
            onClose={() => setEditing(null)}
            build={() => ({ name, is_active: active })}
          >
            {(err) => (
              <>
                <Input
                  label="Name"
                  placeholder="e.g. Gul Ahmed"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  error={err('name')}
                  autoFocus
                />
                {editing !== 'new' && <Switch label="In use" checked={active} onCheckedChange={setActive} />}
              </>
            )}
          </FormShell>
        )}
      </Modal>
    </div>
  )
}

// ---------------------------------------------------------------- size sets

function SizeSetsTab() {
  const sets = useSizeSets()
  const [editing, setEditing] = useState<Editing<SizeSet>>(null)
  const [name, setName] = useState('')
  const [values, setValues] = useState('')
  const [active, setActive] = useState(true)
  const open = (s: SizeSet | 'new') => {
    setEditing(s)
    setName(s === 'new' ? '' : s.name)
    setValues(s === 'new' ? '' : s.values.join(', '))
    setActive(s === 'new' ? true : s.is_active)
  }
  if (sets.isPending) return <Spinner />
  return (
    <div className="space-y-3">
      <div className="flex justify-end">
        <AddButton onClick={() => open('new')}>Add size set</AddButton>
      </div>
      <Table>
        <THead>
          <tr>
            <TH>Name</TH>
            <TH>Sizes (in order)</TH>
            <TH>Status</TH>
            <TH className="w-12">
              <span className="sr-only">Edit</span>
            </TH>
          </tr>
        </THead>
        <TBody>
          {(sets.data ?? []).map((s) => (
            <TR key={s.id}>
              <TD className="font-semibold whitespace-nowrap">{s.name}</TD>
              <TD className="text-muted">{s.values.join(', ')}</TD>
              <TD>
                <Status on={s.is_active} />
              </TD>
              <TD>
                <EditButton label={s.name} onClick={() => open(s)} />
              </TD>
            </TR>
          ))}
        </TBody>
      </Table>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing === 'new' ? 'Add size set' : 'Edit size set'}
      >
        {editing !== null && (
          <FormShell
            kind="size-sets"
            id={editing === 'new' ? undefined : editing.id}
            label="Size set"
            onClose={() => setEditing(null)}
            build={() => ({ name, values: values.split(','), is_active: active })}
          >
            {(err) => (
              <>
                <Input
                  label="Name"
                  placeholder="e.g. Kurta sizes"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  error={err('name')}
                  autoFocus
                />
                <Input
                  label="Sizes"
                  placeholder="36, 38, 40, 42"
                  value={values}
                  onChange={(e) => setValues(e.target.value)}
                  error={err('values')}
                  hint="Separate with commas, in the order you want them."
                />
                {editing !== 'new' && <Switch label="In use" checked={active} onCheckedChange={setActive} />}
              </>
            )}
          </FormShell>
        )}
      </Modal>
    </div>
  )
}

// -------------------------------------------------------------------- units

function UnitsTab() {
  const units = useUnits()
  const [editing, setEditing] = useState<Editing<Unit>>(null)
  const [form, setForm] = useState({ name: '', short_name: '', allow_decimal: false, is_active: true })
  const open = (u: Unit | 'new') => {
    setEditing(u)
    setForm(u === 'new' ? { name: '', short_name: '', allow_decimal: false, is_active: true } : { ...u })
  }
  if (units.isPending) return <Spinner />
  return (
    <div className="space-y-3">
      <div className="flex justify-end">
        <AddButton onClick={() => open('new')}>Add unit</AddButton>
      </div>
      <Table>
        <THead>
          <tr>
            <TH>Name</TH>
            <TH>Short</TH>
            <TH>Quantities</TH>
            <TH>Status</TH>
            <TH className="w-12">
              <span className="sr-only">Edit</span>
            </TH>
          </tr>
        </THead>
        <TBody>
          {(units.data ?? []).map((u) => (
            <TR key={u.id}>
              <TD className="font-semibold">{u.name}</TD>
              <TD className="font-mono text-xs">{u.short_name}</TD>
              <TD>{u.allow_decimal ? 'Decimals (2.5)' : 'Whole numbers'}</TD>
              <TD>
                <Status on={u.is_active} />
              </TD>
              <TD>
                <EditButton label={u.name} onClick={() => open(u)} />
              </TD>
            </TR>
          ))}
        </TBody>
      </Table>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing === 'new' ? 'Add unit' : 'Edit unit'}
      >
        {editing !== null && (
          <FormShell
            kind="units"
            id={editing === 'new' ? undefined : editing.id}
            label="Unit"
            onClose={() => setEditing(null)}
            build={() => form}
          >
            {(err) => (
              <>
                <div className="grid gap-4 sm:grid-cols-[1fr_8rem]">
                  <Input
                    label="Name"
                    placeholder="e.g. Dozen, Than"
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    error={err('name')}
                    autoFocus
                  />
                  <Input
                    label="Short"
                    placeholder="dz"
                    value={form.short_name}
                    onChange={(e) => setForm({ ...form, short_name: e.target.value })}
                    error={err('short_name')}
                    maxLength={10}
                  />
                </div>
                <Switch
                  label="Allow decimals"
                  description="On for fabric sold by length (2.5 m). Cannot change once products use it."
                  checked={form.allow_decimal}
                  onCheckedChange={(v) => setForm({ ...form, allow_decimal: v })}
                />
                {err('allow_decimal') && <p className="text-sm text-maroon">{err('allow_decimal')}</p>}
                {editing !== 'new' && (
                  <Switch
                    label="In use"
                    checked={form.is_active}
                    onCheckedChange={(v) => setForm({ ...form, is_active: v })}
                  />
                )}
              </>
            )}
          </FormShell>
        )}
      </Modal>
    </div>
  )
}

// ------------------------------------------------------------------- colors

function ColorsTab() {
  const colors = useColors()
  const save = useSaveSetup('colors')
  const [name, setName] = useState('')
  const add = (event: FormEvent) => {
    event.preventDefault()
    if (!name.trim()) return
    save.mutate(
      { name: name.trim() },
      {
        onSuccess: () => {
          setName('')
          toast('Color added.')
        },
        onError: (err) => toast(errorMessage(err), 'error'),
      },
    )
  }
  if (colors.isPending) return <Spinner />
  return (
    <div className="space-y-4">
      <form onSubmit={add} className="flex max-w-md gap-2">
        <Input
          className="flex-1"
          aria-label="New color"
          placeholder="e.g. Mehndi green"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <Button type="submit" loading={save.isPending}>
          Add
        </Button>
      </form>
      <p className="text-sm text-muted">New colors typed in the product form are added here by themselves.</p>
      <div className="flex flex-wrap gap-2">
        {(colors.data ?? []).map((c) => (
          <span
            key={c.id}
            className="rounded-full border border-line bg-surface px-3.5 py-1.5 text-sm font-semibold"
          >
            {c.name}
          </span>
        ))}
        {colors.data?.length === 0 && <span className="text-sm text-muted">No colors yet.</span>}
      </div>
    </div>
  )
}

export default function CatalogSetupPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost" size="icon" aria-label="Back to products">
          <Link to="/products">
            <ArrowLeft className="size-5" />
          </Link>
        </Button>
        <div>
          <p className="text-sm font-semibold text-accent-text">Products</p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Setup</h1>
        </div>
      </div>
      <Tabs defaultValue="categories">
        <div className="-mx-4 overflow-x-auto px-4 md:mx-0 md:px-0">
          <TabsList>
            <TabsTrigger value="categories">Categories</TabsTrigger>
            <TabsTrigger value="brands">Brands</TabsTrigger>
            <TabsTrigger value="sizes">Size sets</TabsTrigger>
            <TabsTrigger value="colors">Colors</TabsTrigger>
            <TabsTrigger value="units">Units</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="categories">
          <CategoriesTab />
        </TabsContent>
        <TabsContent value="brands">
          <BrandsTab />
        </TabsContent>
        <TabsContent value="sizes">
          <SizeSetsTab />
        </TabsContent>
        <TabsContent value="colors">
          <ColorsTab />
        </TabsContent>
        <TabsContent value="units">
          <UnitsTab />
        </TabsContent>
      </Tabs>
    </div>
  )
}
