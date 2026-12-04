import { ArrowRightLeft, Layers, PackagePlus, Search, SlidersVertical, Tags } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import {
  Badge,
  Button,
  EmptyState,
  Input,
  Modal,
  QtyInput,
  Select,
  Spinner,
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
import { useCurrentUser } from '@/features/auth/useMe'
import { labelsLink } from '@/features/labels/api'
import { cn } from '@/lib/cn'
import { errorMessage } from '@/lib/errors'
import { formatMoney, formatQty } from '@/lib/money'
import { session } from '@/lib/session'
import {
  MOVEMENT_LABELS,
  REASON_LABELS,
  REASONS_IN,
  REASONS_OUT,
  variantLabel,
  type AdjustReason,
  type MovementType,
  type StockRow,
} from '@/lib/types'
import { useAdjust, useMovements, useReceive, useStock, useTransfer } from '../api'
import { LinesEditor, type Line } from '../components/LinesEditor'

function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null
  return (
    <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
      {errorMessage(error)}
    </p>
  )
}

function ModalActions({
  onClose,
  loading,
  label,
  disabled,
}: {
  onClose: () => void
  loading: boolean
  label: string
  disabled?: boolean
}) {
  return (
    <div className="flex justify-end gap-2 pt-2">
      <Button type="button" variant="secondary" onClick={onClose}>
        Cancel
      </Button>
      <Button type="submit" loading={loading} disabled={disabled}>
        {label}
      </Button>
    </div>
  )
}

// ---------------------------------------------------------------- receive

function ReceiveForm({ onClose }: { onClose: () => void }) {
  const receive = useReceive()
  const [lines, setLines] = useState<Line[]>([])
  const [reference, setReference] = useState('')
  const [note, setNote] = useState('')
  const [done, setDone] = useState<Line[] | null>(null)
  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    receive.mutate(
      { lines: lines.map((l) => ({ variant: l.row.id, quantity: l.quantity })), reference, note },
      {
        onSuccess: () => {
          toast(`Stock received for ${lines.length} item(s).`)
          setDone(lines)
        },
      },
    )
  }
  if (done) {
    // New stock usually needs tags: pieces get one label each, meter/yard one per roll.
    const link = labelsLink(
      done.map((l) => ({
        variant: l.row.id,
        copies: l.row.allow_decimal ? 1 : Math.min(500, Math.floor(Number(l.quantity))),
      })),
    )
    return (
      <div className="space-y-4">
        <p className="text-sm">
          Stock received for {done.length} item{done.length === 1 ? '' : 's'}. Print barcode labels for the
          new stock?
        </p>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Done
          </Button>
          <Button asChild>
            <Link to={link}>
              <Tags className="size-4" aria-hidden /> Print labels
            </Link>
          </Button>
        </div>
      </div>
    )
  }
  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <LinesEditor lines={lines} onChange={setLines} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label="Supplier bill no. (optional)"
          value={reference}
          onChange={(e) => setReference(e.target.value)}
        />
        <Input label="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
      </div>
      <ErrorNote error={receive.error} />
      <ModalActions
        onClose={onClose}
        loading={receive.isPending}
        label="Receive stock"
        disabled={!lines.length || lines.some((l) => !Number(l.quantity))}
      />
    </form>
  )
}

// --------------------------------------------------------------- transfer

function TransferForm({ onClose }: { onClose: () => void }) {
  const me = useCurrentUser()
  const transfer = useTransfer()
  const current = Number(session.getBranchId())
  const others = me.branches.filter((b) => b.id !== current)
  const [to, setTo] = useState(others[0] ? String(others[0].id) : '')
  const [lines, setLines] = useState<Line[]>([])
  const [note, setNote] = useState('')

  if (others.length === 0) {
    return (
      <p className="text-sm text-muted">
        You have only one branch. Add another branch in Settings to transfer stock.
      </p>
    )
  }
  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    transfer.mutate(
      { to_branch: Number(to), lines: lines.map((l) => ({ variant: l.row.id, quantity: l.quantity })), note },
      {
        onSuccess: (result) => {
          toast(`Transfer ${result.reference} done.`)
          onClose()
        },
      },
    )
  }
  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <Select
        label="Send to branch"
        value={to}
        onChange={(e) => setTo(e.target.value)}
        options={others.map((b) => ({ value: String(b.id), label: `${b.name} (${b.code})` }))}
      />
      <LinesEditor lines={lines} onChange={setLines} />
      <Input label="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
      <p className="text-sm text-muted">Stock leaves this branch and arrives in the other branch at once.</p>
      <ErrorNote error={transfer.error} />
      <ModalActions
        onClose={onClose}
        loading={transfer.isPending}
        label="Send stock"
        disabled={!lines.length || lines.some((l) => !Number(l.quantity))}
      />
    </form>
  )
}

// ----------------------------------------------------------------- adjust

function AdjustForm({ row, onClose }: { row: StockRow; onClose: () => void }) {
  const adjust = useAdjust()
  const [reason, setReason] = useState<AdjustReason>('damaged')
  const [amount, setAmount] = useState('')
  const [note, setNote] = useState('')
  const counting = reason === 'count_correction'
  const direction = REASONS_OUT.includes(reason) ? -1 : REASONS_IN.includes(reason) ? 1 : 0
  const after = counting ? amount : amount ? String(Number(row.stock) + direction * Number(amount)) : ''

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    const data = counting ? { counted: amount } : { quantity_change: direction < 0 ? `-${amount}` : amount }
    adjust.mutate(
      { variant: row.id, reason, note, ...data },
      {
        onSuccess: () => {
          toast('Stock adjusted.')
          onClose()
        },
      },
    )
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <div className="rounded-xl bg-surface-2 p-3 text-sm">
        <p className="font-semibold">
          {row.product_name} <span className="font-normal text-muted">{variantLabel(row)}</span>
        </p>
        <p className="text-muted">
          {row.sku} · now{' '}
          <span className="num font-semibold text-text">{formatQty(row.stock, row.unit)}</span>
        </p>
      </div>
      <Select
        label="Reason"
        value={reason}
        onChange={(e) => {
          setReason(e.target.value as AdjustReason)
          setAmount('')
        }}
        options={(Object.keys(REASON_LABELS) as AdjustReason[]).map((r) => ({
          value: r,
          label: REASON_LABELS[r],
        }))}
      />
      <QtyInput
        label={counting ? 'Counted on the shelf' : direction < 0 ? 'Quantity to remove' : 'Quantity to add'}
        unit={row.unit}
        allowDecimal={row.allow_decimal}
        value={amount}
        onValueChange={setAmount}
        hint={
          after !== '' ? `Stock after: ${formatQty(String(Number(after).toFixed(3)), row.unit)}` : undefined
        }
        autoFocus
      />
      <Input
        label="Note"
        placeholder="e.g. stained while unpacking"
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      {reason === 'cut_piece_waste' && (
        <p className="text-sm text-muted">
          Tip: a last small piece can also be sold at a lower price instead.
        </p>
      )}
      <ErrorNote error={adjust.error} />
      <ModalActions onClose={onClose} loading={adjust.isPending} label="Save adjustment" disabled={!amount} />
    </form>
  )
}

// ----------------------------------------------------------------- history

const TYPE_TONE: Partial<Record<MovementType, 'paid' | 'unpaid' | 'partial' | 'neutral'>> = {
  opening: 'neutral',
  purchase: 'paid',
  transfer_in: 'paid',
  return: 'paid',
  sale: 'neutral',
  transfer_out: 'partial',
  adjustment: 'unpaid',
}

function HistoryTab() {
  const me = useCurrentUser()
  const [type, setType] = useState<MovementType | ''>('')
  const [page, setPage] = useState(1)
  const movements = useMovements({ movement_type: type, page })
  const rows = movements.data?.results ?? []
  const pages = movements.data ? Math.max(1, Math.ceil(movements.data.count / 50)) : 1
  return (
    <div className="space-y-3">
      <Select
        aria-label="Type"
        className="max-w-xs"
        value={type}
        onChange={(e) => {
          setType(e.target.value as MovementType | '')
          setPage(1)
        }}
        options={[
          { value: '', label: 'All changes' },
          ...(Object.keys(MOVEMENT_LABELS) as MovementType[]).map((t) => ({
            value: t,
            label: MOVEMENT_LABELS[t],
          })),
        ]}
      />
      {movements.isPending ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState icon={<Layers className="size-8" />} title="No stock changes yet" />
      ) : (
        <Table>
          <THead>
            <tr>
              <TH>When</TH>
              <TH>Item</TH>
              <TH>Change</TH>
              <TH numeric>Qty</TH>
              <TH numeric className="hidden sm:table-cell">
                After
              </TH>
              {me.permissions.can_see_cost && (
                <TH numeric className="hidden lg:table-cell">
                  Cost
                </TH>
              )}
              <TH className="hidden md:table-cell">By / ref</TH>
            </tr>
          </THead>
          <TBody>
            {rows.map((m) => (
              <TR key={m.id}>
                <TD className="text-xs whitespace-nowrap text-muted">
                  {new Date(m.created_at).toLocaleString('en-PK', {
                    dateStyle: 'medium',
                    timeStyle: 'short',
                  })}
                </TD>
                <TD>
                  <p className="font-semibold">{m.product_name}</p>
                  <p className="text-xs text-muted">
                    {variantLabel(m)} · {m.sku}
                  </p>
                </TD>
                <TD>
                  <Badge tone={TYPE_TONE[m.movement_type] ?? 'neutral'}>
                    {MOVEMENT_LABELS[m.movement_type]}
                  </Badge>
                  {m.reason && <p className="mt-1 text-xs text-muted">{REASON_LABELS[m.reason]}</p>}
                </TD>
                <TD
                  numeric
                  className={cn(
                    Number(m.quantity) < 0
                      ? 'text-maroon dark:text-red-300'
                      : 'text-fern dark:text-emerald-300',
                  )}
                >
                  {Number(m.quantity) > 0 ? '+' : ''}
                  {formatQty(m.quantity, m.unit)}
                </TD>
                <TD numeric className="hidden sm:table-cell">
                  {formatQty(m.balance_after)}
                </TD>
                {me.permissions.can_see_cost && (
                  <TD numeric className="hidden lg:table-cell">
                    {m.cost_price ? formatMoney(m.cost_price) : '—'}
                  </TD>
                )}
                <TD className="hidden text-xs text-muted md:table-cell">
                  {m.user_name}
                  {m.reference && <span className="block font-mono">{m.reference}</span>}
                  {m.note && <span className="block">{m.note}</span>}
                </TD>
              </TR>
            ))}
          </TBody>
        </Table>
      )}
      {pages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-sm text-muted">
            Page {page} of {pages}
          </span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      )}
    </div>
  )
}

// -------------------------------------------------------------------- page

function StockTab() {
  const [params] = useSearchParams()
  const product = params.get('product') ?? undefined
  const [q, setQ] = useState('')
  const [low, setLow] = useState(false)
  const [page, setPage] = useState(1)
  const stock = useStock({ q: q.trim() || undefined, low, product, page })
  const [adjusting, setAdjusting] = useState<StockRow | null>(null)
  const rows = stock.data?.results ?? []
  const pages = stock.data ? Math.max(1, Math.ceil(stock.data.count / 50)) : 1

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-3">
        <Input
          className="min-w-56 flex-1"
          prefix={<Search className="size-4" aria-hidden />}
          placeholder="Search or scan"
          value={q}
          onChange={(e) => {
            setQ(e.target.value)
            setPage(1)
          }}
          aria-label="Search stock"
        />
        <button
          type="button"
          aria-pressed={low}
          onClick={() => {
            setLow(!low)
            setPage(1)
          }}
          className={cn(
            'h-11 rounded-xl border px-4 text-sm font-semibold',
            low ? 'border-maroon bg-maroon-light text-maroon' : 'border-line bg-surface text-muted',
          )}
        >
          Low stock only
        </button>
        {product && (
          <Button asChild variant="ghost">
            <Link to="/stock">Show all items</Link>
          </Button>
        )}
      </div>
      {stock.isPending ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<Layers className="size-8" />}
          title={low ? 'Nothing is low' : 'No items'}
          description={low ? 'Every item is above its low stock level.' : 'Add products first.'}
        />
      ) : (
        <Table>
          <THead>
            <tr>
              <TH>Item</TH>
              <TH className="hidden sm:table-cell">SKU</TH>
              <TH numeric>Stock</TH>
              <TH className="w-28">
                <span className="sr-only">Actions</span>
              </TH>
            </tr>
          </THead>
          <TBody>
            {rows.map((row) => {
              const isLow = Number(row.stock) <= Number(row.low_stock_level)
              return (
                <TR key={row.id}>
                  <TD>
                    <p className="font-semibold">{row.product_name}</p>
                    <p className="text-xs text-muted">
                      {row.article_no} · {variantLabel(row)}
                    </p>
                  </TD>
                  <TD className="hidden font-mono text-xs sm:table-cell">{row.sku}</TD>
                  <TD numeric className={cn(isLow && 'text-maroon dark:text-red-300')}>
                    {formatQty(row.stock, row.unit)}
                    {isLow && <span className="block text-xs font-semibold">Low</span>}
                  </TD>
                  <TD>
                    <Button variant="secondary" size="sm" onClick={() => setAdjusting(row)}>
                      <SlidersVertical className="size-4" aria-hidden /> Adjust
                    </Button>
                  </TD>
                </TR>
              )
            })}
          </TBody>
        </Table>
      )}
      {pages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-sm text-muted">
            Page {page} of {pages}
          </span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      )}
      <Modal open={adjusting !== null} onOpenChange={(o) => !o && setAdjusting(null)} title="Adjust stock">
        {adjusting && <AdjustForm row={adjusting} onClose={() => setAdjusting(null)} />}
      </Modal>
    </div>
  )
}

export default function StockPage() {
  const me = useCurrentUser()
  const [dialog, setDialog] = useState<'receive' | 'transfer' | null>(null)
  const branch = me.branches.find((b) => b.id === Number(session.getBranchId()))
  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-accent-text">
            {branch ? `${branch.name} branch` : me.store.name}
          </p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Stock</h1>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => setDialog('transfer')}>
            <ArrowRightLeft className="size-4" aria-hidden /> Transfer
          </Button>
          <Button onClick={() => setDialog('receive')}>
            <PackagePlus className="size-4" aria-hidden /> Receive stock
          </Button>
        </div>
      </div>

      <Tabs defaultValue="stock">
        <TabsList>
          <TabsTrigger value="stock">Stock</TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
        </TabsList>
        <TabsContent value="stock">
          <StockTab />
        </TabsContent>
        <TabsContent value="history">
          <HistoryTab />
        </TabsContent>
      </Tabs>

      <Modal
        open={dialog === 'receive'}
        onOpenChange={(o) => !o && setDialog(null)}
        title="Receive stock"
        description="New stock arrived in this branch."
        className="sm:max-w-2xl"
      >
        {dialog === 'receive' && <ReceiveForm onClose={() => setDialog(null)} />}
      </Modal>
      <Modal
        open={dialog === 'transfer'}
        onOpenChange={(o) => !o && setDialog(null)}
        title="Transfer stock"
        description="Send items from this branch to another branch."
        className="sm:max-w-2xl"
      >
        {dialog === 'transfer' && <TransferForm onClose={() => setDialog(null)} />}
      </Modal>
    </div>
  )
}
