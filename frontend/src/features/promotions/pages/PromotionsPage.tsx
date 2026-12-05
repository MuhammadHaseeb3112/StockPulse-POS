import { CalendarRange, Eye, Pencil, Plus, Power, Search, Store, Tag } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import {
  Badge,
  Button,
  Card,
  ChipGroup,
  EmptyState,
  Input,
  Modal,
  MoneyInput,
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
  type BadgeTone,
} from '@/components/ui'
import { useBranches } from '@/features/settings/api'
import { useDebounced } from '@/features/sales/useDebounced'
import { cn } from '@/lib/cn'
import { errorMessage, fieldError } from '@/lib/errors'
import { formatMoney } from '@/lib/money'
import { variantLabel, type PromoStatus, type PromoType, type Promotion } from '@/lib/types'
import { usePromotionItems, usePromotions, useSavePromotion, type PromotionInput } from '../api'
import { TargetEditor, type TargetDraft } from '../components/TargetEditor'
import {
  defaultDates,
  fromLocalInput,
  offerText,
  PROMO_TYPE_LABELS,
  shortDateTime,
  STATUS_LABELS,
  toLocalInput,
} from '../promo'

const STATUS_TONE: Record<PromoStatus, BadgeTone> = {
  running: 'paid',
  upcoming: 'partial',
  ended: 'neutral',
  off: 'voided',
}

const FILTERS: { value: PromoStatus | ''; label: string }[] = [
  { value: 'running', label: 'Running' },
  { value: 'upcoming', label: 'Upcoming' },
  { value: 'ended', label: 'Ended' },
  { value: 'off', label: 'Off' },
  { value: '', label: 'All' },
]

const TYPE_OPTIONS = (Object.keys(PROMO_TYPE_LABELS) as PromoType[]).map((value) => ({
  value,
  label: PROMO_TYPE_LABELS[value],
}))

// ---------------------------------------------------------------------- form

function PromotionForm({ promotion, onClose }: { promotion: Promotion | null; onClose: () => void }) {
  const branches = useBranches()
  const save = useSavePromotion()
  const dates = defaultDates()
  const [name, setName] = useState(promotion?.name ?? '')
  const [promoType, setPromoType] = useState<PromoType>(promotion?.promo_type ?? 'percent')
  const [value, setValue] = useState(promotion ? String(Number(promotion.value)) : '')
  const [starts, setStarts] = useState(promotion ? toLocalInput(promotion.starts_at) : dates.starts)
  const [ends, setEnds] = useState(promotion ? toLocalInput(promotion.ends_at) : dates.ends)
  const [allBranches, setAllBranches] = useState(promotion?.all_branches ?? true)
  const [branchIds, setBranchIds] = useState<number[]>(promotion?.branches.map((b) => b.id) ?? [])
  const [isActive, setIsActive] = useState(promotion?.is_active ?? true)
  const [targets, setTargets] = useState<TargetDraft[]>(
    promotion?.targets.map((t) => ({
      category: t.category,
      brand: t.brand,
      product: t.product,
      variant: t.variant,
      size: t.size,
      color: t.color,
      label: t.label,
    })) ?? [],
  )

  const branchOptions = [
    ...(branches.data ?? []).map((b) => ({ value: b.id, label: b.name })),
    ...(promotion?.branches ?? [])
      .filter((b) => !(branches.data ?? []).some((own) => own.id === b.id))
      .map((b) => ({ value: b.id, label: b.name })),
  ]

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    const data: PromotionInput = {
      name: name.trim(),
      promo_type: promoType,
      value: value || '0',
      starts_at: fromLocalInput(starts),
      ends_at: fromLocalInput(ends),
      all_branches: allBranches,
      branches: allBranches ? [] : branchIds,
      is_active: isActive,
      targets: targets.map(({ label: _label, ...t }) => t),
    }
    save.mutate(
      { id: promotion?.id, ...data },
      {
        onSuccess: () => {
          toast(promotion ? 'Promotion saved.' : 'Promotion added.')
          onClose()
        },
      },
    )
  }
  const err = (f: string) => fieldError(save.error, f)
  const known = ['name', 'value', 'promo_type', 'starts_at', 'ends_at', 'branches', 'targets']

  return (
    <form onSubmit={onSubmit} className="space-y-5">
      <Input
        label="Name"
        placeholder="e.g. Eid Sale, Winter Clearance"
        value={name}
        onChange={(e) => setName(e.target.value)}
        error={err('name')}
        autoFocus
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label="Type"
          value={promoType}
          onChange={(e) => setPromoType(e.target.value as PromoType)}
          options={TYPE_OPTIONS}
          error={err('promo_type')}
        />
        {promoType === 'percent' ? (
          <Input
            label="Percent off"
            inputMode="decimal"
            suffix="%"
            placeholder="20"
            value={value}
            onChange={(e) => /^\d{0,3}(\.\d{0,2})?$/.test(e.target.value) && setValue(e.target.value)}
            error={err('value')}
          />
        ) : (
          <MoneyInput
            label={promoType === 'amount_off' ? 'Rs off each item' : 'New price of each item'}
            value={value}
            onValueChange={setValue}
            error={err('value')}
          />
        )}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          type="datetime-local"
          label="Starts"
          value={starts}
          onChange={(e) => setStarts(e.target.value)}
          error={err('starts_at')}
        />
        <Input
          type="datetime-local"
          label="Ends"
          value={ends}
          onChange={(e) => setEnds(e.target.value)}
          error={err('ends_at')}
        />
      </div>

      <TargetEditor targets={targets} onChange={setTargets} error={err('targets')} />

      <div className="space-y-3">
        <Switch
          label="All branches"
          description="Also covers branches you open later."
          checked={allBranches}
          onCheckedChange={setAllBranches}
        />
        {!allBranches && (
          <ChipGroup
            label="Branches"
            options={branchOptions}
            value={branchIds}
            onChange={setBranchIds}
            error={err('branches')}
          />
        )}
        {promotion && <Switch label="On" checked={isActive} onCheckedChange={setIsActive} />}
      </div>

      {save.error && !known.some((f) => err(f)) && (
        <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex justify-end gap-2 pt-1">
        <Button type="button" variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" loading={save.isPending}>
          {promotion ? 'Save' : 'Add promotion'}
        </Button>
      </div>
    </form>
  )
}

// ---------------------------------------------------------------- items list

function PromotionItems({ promotion }: { promotion: Promotion }) {
  const items = usePromotionItems(promotion.id)
  if (items.isPending) return <Spinner />
  if (items.error) return <p className="text-sm text-maroon">{errorMessage(items.error)}</p>
  const rows = items.data.items
  if (rows.length === 0) {
    return (
      <EmptyState
        icon={<Tag className="size-8" />}
        title="No items match"
        description="Check the category, product, size and color of this promotion."
      />
    )
  }
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">
        {items.data.count} item{items.data.count === 1 ? '' : 's'} on this sale
        {items.data.count > rows.length ? ` (first ${rows.length} shown)` : ''}.
      </p>
      <Table>
        <THead>
          <tr>
            <TH>Item</TH>
            <TH className="text-right">Price</TH>
            <TH className="text-right">Sale price</TH>
          </tr>
        </THead>
        <TBody>
          {rows.map((row) => (
            <TR key={row.variant}>
              <TD>
                <p className="font-semibold">{row.product_name}</p>
                <p className="text-xs text-muted">
                  {variantLabel(row)} · <span className="font-mono">{row.sku}</span>
                </p>
              </TD>
              <TD className="num text-right text-muted line-through">{formatMoney(row.list_price)}</TD>
              <TD className="num text-right font-bold">
                {Number(row.discount) > 0 ? (
                  formatMoney(row.price)
                ) : (
                  <span className="text-muted">No change</span>
                )}
              </TD>
            </TR>
          ))}
        </TBody>
      </Table>
    </div>
  )
}

// ---------------------------------------------------------------------- card

function PromotionCard({
  promotion,
  onEdit,
  onItems,
}: {
  promotion: Promotion
  onEdit: () => void
  onItems: () => void
}) {
  const save = useSavePromotion()
  const toggle = () =>
    save.mutate(
      { id: promotion.id, is_active: !promotion.is_active },
      {
        onSuccess: () => toast(promotion.is_active ? 'Promotion turned off.' : 'Promotion turned on.'),
        onError: (error) => toast(errorMessage(error), 'error'),
      },
    )
  return (
    <Card
      className={cn(
        'relative flex flex-col gap-4 overflow-hidden p-5',
        promotion.status === 'running' && 'border-thread',
      )}
    >
      {/* Price-tag notch: a small clothing touch. */}
      <span
        aria-hidden
        className={cn(
          'absolute top-5 -right-3 size-6 rounded-full border border-line bg-bg',
          promotion.status === 'running' && 'border-thread',
        )}
      />
      <div className="flex items-start justify-between gap-3 pr-4">
        <div className="min-w-0">
          <h2 className="truncate text-lg font-bold">{promotion.name}</h2>
          <p className="num mt-1 text-2xl font-extrabold text-thread-dark dark:text-thread">
            {offerText(promotion.promo_type, promotion.value)}
          </p>
        </div>
        <Badge tone={STATUS_TONE[promotion.status]}>{STATUS_LABELS[promotion.status]}</Badge>
      </div>
      <div className="space-y-1.5 text-sm text-muted">
        <p className="flex items-center gap-2">
          <CalendarRange className="size-4 shrink-0" aria-hidden />
          {shortDateTime(promotion.starts_at)} – {shortDateTime(promotion.ends_at)}
        </p>
        <p className="flex items-center gap-2">
          <Store className="size-4 shrink-0" aria-hidden />
          {promotion.all_branches ? 'All branches' : promotion.branches.map((b) => b.name).join(', ')}
        </p>
      </div>
      <ul className="flex flex-wrap gap-1.5">
        {promotion.targets.slice(0, 6).map((t) => (
          <li key={t.id} className="rounded-full bg-surface-2 px-2.5 py-1 text-xs font-semibold">
            {t.label}
          </li>
        ))}
        {promotion.targets.length > 6 && (
          <li className="rounded-full px-2.5 py-1 text-xs text-muted">
            +{promotion.targets.length - 6} more
          </li>
        )}
      </ul>
      <div className="mt-auto flex flex-wrap gap-2 border-t border-line pt-3">
        <Button variant="ghost" size="sm" onClick={onItems}>
          <Eye className="size-4" aria-hidden /> Items
        </Button>
        <Button variant="ghost" size="sm" onClick={onEdit}>
          <Pencil className="size-4" aria-hidden /> Edit
        </Button>
        <Button variant="ghost" size="sm" className="ml-auto" onClick={toggle} loading={save.isPending}>
          <Power className="size-4" aria-hidden /> {promotion.is_active ? 'Turn off' : 'Turn on'}
        </Button>
      </div>
    </Card>
  )
}

// ---------------------------------------------------------------------- page

export default function PromotionsPage() {
  const [status, setStatus] = useState<PromoStatus | ''>('running')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const q = useDebounced(search.trim(), 250)
  const list = usePromotions(status, q, page)
  const [editing, setEditing] = useState<Promotion | 'new' | null>(null)
  const [viewing, setViewing] = useState<Promotion | null>(null)
  const rows = list.data?.results ?? []
  const pages = list.data ? Math.max(1, Math.ceil(list.data.count / 50)) : 1

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Promotions</h1>
          <p className="mt-1 max-w-xl text-sm text-muted">
            Eid and season sales. The till uses the lowest sale price for each item by itself; no need to
            reprint tags.
          </p>
        </div>
        <Button onClick={() => setEditing('new')}>
          <Plus className="size-4" aria-hidden /> New promotion
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div role="tablist" aria-label="Show" className="flex flex-wrap gap-1 rounded-xl bg-surface-2 p-1">
          {FILTERS.map((f) => (
            <button
              key={f.label}
              type="button"
              role="tab"
              aria-selected={status === f.value}
              onClick={() => {
                setStatus(f.value)
                setPage(1)
              }}
              className={cn(
                'h-9 rounded-lg px-3 text-sm font-semibold',
                status === f.value ? 'bg-surface text-text shadow-sm' : 'text-muted',
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
        <Input
          className="min-w-56 flex-1"
          prefix={<Search className="size-4" aria-hidden />}
          placeholder="Search by name"
          aria-label="Search promotions"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
        />
      </div>

      {list.isPending ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<Tag className="size-8" />}
          title={status === 'running' && !q ? 'No sale running' : 'No promotions'}
          description="Start an Eid or season sale on a category, brand, product, size or color."
          action={
            <Button onClick={() => setEditing('new')}>
              <Plus className="size-4" aria-hidden /> New promotion
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {rows.map((promotion) => (
            <PromotionCard
              key={promotion.id}
              promotion={promotion}
              onEdit={() => setEditing(promotion)}
              onItems={() => setViewing(promotion)}
            />
          ))}
        </div>
      )}

      {pages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-sm text-muted">
            Page {page} of {pages}
          </span>
          <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      )}

      <Modal
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing === 'new' ? 'New promotion' : 'Edit promotion'}
        className="sm:max-w-2xl"
      >
        {editing !== null && (
          <PromotionForm promotion={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />
        )}
      </Modal>
      <Modal
        open={viewing !== null}
        onOpenChange={(open) => !open && setViewing(null)}
        title={viewing ? `${viewing.name} · items` : 'Items'}
        className="sm:max-w-2xl"
      >
        {viewing && <PromotionItems promotion={viewing} />}
      </Modal>
    </div>
  )
}
