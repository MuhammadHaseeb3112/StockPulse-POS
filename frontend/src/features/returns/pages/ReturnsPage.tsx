import { ArrowRightLeft, Printer, ReceiptText, Search, Trash2, Undo2 } from 'lucide-react'
import { useMemo, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Spinner,
  Tabs,
  TabsList,
  TabsTrigger,
} from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { usePaymentAccounts } from '@/features/settings/api'
import { cartItems, useQuote, useSale, type CartLine } from '@/features/sales/api'
import { newKey, toLine } from '@/features/sales/cart'
import { ItemFinder } from '@/features/sales/components/ItemFinder'
import { PrintPortal } from '@/features/sales/components/PrintPortal'
import { useDebounced } from '@/features/sales/useDebounced'
import { cn } from '@/lib/cn'
import { errorMessage } from '@/lib/errors'
import { formatMoney, formatQty, fromPaisa, normalizeDecimalInput, toPaisa } from '@/lib/money'
import {
  METHOD_LABELS,
  type ItemCondition,
  type PaymentAccountType,
  type RefundMethod,
  type Sale,
  type SaleReturn,
} from '@/lib/types'
import {
  findBill,
  useCreateReturn,
  useExchange,
  useReturn,
  useReturnPreview,
  useReturns,
  type ReturnLineInput,
} from '../api'
import { ReturnDocument } from '../components/ReturnDocument'

const PAY_METHODS: PaymentAccountType[] = ['cash', 'jazzcash', 'easypaisa', 'bank', 'card']

function Chips<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T
  options: Array<{ value: T; label: string }>
  onChange: (v: T) => void
  label: string
}) {
  return (
    <div className="flex flex-wrap gap-1" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            'rounded-lg px-3 py-2 text-sm font-semibold',
            value === o.value ? 'bg-ink text-linen dark:bg-thread dark:text-ink' : 'bg-surface-2 text-muted',
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

/** How the rest of a refund goes back: cash, an account, or a store credit voucher. */
function RefundChoice({
  method,
  account,
  onChange,
}: {
  method: RefundMethod
  account: string
  onChange: (method: RefundMethod, account: string) => void
}) {
  const accounts = usePaymentAccounts()
  const active = (accounts.data ?? []).filter((a) => a.is_active && a.account_type !== 'cash')
  return (
    <div className="space-y-2">
      <Chips
        label="Give money back as"
        value={method}
        onChange={(m) => onChange(m, m === 'account' && active.length === 1 ? String(active[0].id) : '')}
        options={[
          { value: 'cash', label: 'Cash' },
          { value: 'account', label: 'To account' },
          { value: 'voucher', label: 'Store credit voucher' },
        ]}
      />
      {method === 'account' && (
        <Select
          aria-label="Refund account"
          value={account}
          onChange={(e) => onChange(method, e.target.value)}
          options={[
            { value: '', label: 'Send from…' },
            ...active.map((a) => ({ value: String(a.id), label: a.name })),
          ]}
        />
      )}
      {method === 'voucher' && (
        <p className="text-xs text-muted">
          A voucher code is printed on the slip; the customer spends it later.
        </p>
      )}
    </div>
  )
}

// ------------------------------------------------------------------ slip

function SlipView({
  ret,
  newSale,
  onClose,
}: {
  ret: SaleReturn
  newSale?: Sale | null
  onClose: () => void
}) {
  const me = useCurrentUser()
  return (
    <div className="space-y-4">
      {ret.voucher && (
        <div className="rounded-xl border-2 border-dashed border-thread p-3 text-center">
          <p className="text-xs font-semibold text-muted uppercase">Voucher code</p>
          <p className="font-mono text-3xl font-extrabold tracking-widest">{ret.voucher.code}</p>
          <p className="num font-semibold">{formatMoney(ret.voucher.amount)}</p>
        </div>
      )}
      <div className="max-h-[50vh] overflow-y-auto rounded-xl border border-line p-4">
        <ReturnDocument ret={ret} store={me.store} />
      </div>
      <div className="flex flex-wrap justify-between gap-2">
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => window.print()}>
            <Printer className="size-4" aria-hidden /> Print slip
          </Button>
          {newSale && (
            <Button asChild variant="secondary">
              <Link to={`/sales/${newSale.id}`}>
                <ReceiptText className="size-4" aria-hidden /> New bill {newSale.number}
              </Link>
            </Button>
          )}
        </div>
        <Button onClick={onClose}>Done</Button>
      </div>
      <PrintPortal paper="a5">
        <ReturnDocument ret={ret} store={me.store} />
      </PrintPortal>
    </div>
  )
}

function RecentReturns() {
  const [page, setPage] = useState(1)
  const [open, setOpen] = useState<number | null>(null)
  const list = useReturns(page)
  const one = useReturn(open)
  const rows = list.data?.results ?? []
  const pages = list.data ? Math.max(1, Math.ceil(list.data.count / 50)) : 1
  if (list.isPending) return <Spinner />
  if (!rows.length) return null
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-bold">Recent returns</h2>
      <Card className="overflow-hidden">
        <ul className="divide-y divide-line">
          {rows.map((r) => (
            <li key={r.id}>
              <button
                type="button"
                onClick={() => setOpen(r.id)}
                className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left hover:bg-surface-2"
              >
                <span className="min-w-0">
                  <span className="font-mono text-sm font-semibold">{r.number}</span>{' '}
                  <span className="text-sm text-muted">for {r.sale_number}</span>
                  <span className="block truncate text-xs text-muted">
                    {new Date(r.created_at).toLocaleString('en-PK', {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    })}{' '}
                    · {r.customer_name || 'Walk-in'} · {r.user_name}
                  </span>
                </span>
                <span className="text-right">
                  <span className="num block font-bold">{formatMoney(r.refund_total)}</span>
                  {r.exchange_sale_number ? (
                    <Badge tone="partial">Exchange</Badge>
                  ) : r.voucher ? (
                    <Badge>Voucher</Badge>
                  ) : null}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </Card>
      {pages > 1 && (
        <div className="flex justify-center gap-3">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      )}
      <Modal
        open={open !== null}
        onOpenChange={(o) => !o && setOpen(null)}
        title="Return slip"
        className="sm:max-w-2xl"
      >
        {open !== null &&
          (one.data ? <SlipView ret={one.data} onClose={() => setOpen(null)} /> : <Spinner />)}
      </Modal>
    </section>
  )
}

// ------------------------------------------------------------------ page

export default function ReturnsPage() {
  const me = useCurrentUser()
  const [params, setParams] = useSearchParams()
  const [saleId, setSaleId] = useState<string | undefined>(params.get('sale') ?? undefined)
  const sale = useSale(saleId)
  const [number, setNumber] = useState('')
  const [finding, setFinding] = useState(false)
  const [findError, setFindError] = useState('')
  const [qtys, setQtys] = useState<Record<number, string>>({})
  const [conds, setConds] = useState<Record<number, ItemCondition>>({})
  const [mode, setMode] = useState<'refund' | 'exchange'>('refund')
  const [method, setMethod] = useState<RefundMethod>('cash')
  const [account, setAccount] = useState('')
  const [reason, setReason] = useState('')
  const [lines, setLines] = useState<CartLine[]>([])
  const [payMethod, setPayMethod] = useState<PaymentAccountType>('cash')
  const [payAccount, setPayAccount] = useState('')
  const [payRef, setPayRef] = useState('')
  const [uuid, setUuid] = useState(newKey)
  const [done, setDone] = useState<{ ret: SaleReturn; sale?: Sale } | null>(null)
  const finderRef = useRef<HTMLInputElement>(null)
  const accounts = usePaymentAccounts()
  const create = useCreateReturn()
  const exchange = useExchange()

  const s = sale.data
  const items: ReturnLineInput[] = useMemo(
    () =>
      (s?.items ?? [])
        // Only lines that can still be returned (the bill reloads right after a return is saved).
        .filter((i) => Number(qtys[i.id] || 0) > 0 && Number(i.quantity) > Number(i.returned_quantity))
        .map((i) => ({ sale_item: i.id, quantity: qtys[i.id], condition: conds[i.id] ?? 'restock' })),
    [s, qtys, conds],
  )
  const debouncedItems = useDebounced(items, 250)
  const preview = useReturnPreview(s?.id, debouncedItems)
  const refundOf = new Map(preview.data?.lines.map((l) => [l.sale_item, l.refund_amount]))

  const debouncedLines = useDebounced(lines, 250)
  const quote = useQuote(debouncedLines, '0')
  const available = preview.data && items.length ? toPaisa(preview.data.available) : 0
  const newTotal = lines.length && quote.data ? toPaisa(quote.data.total) : 0
  const diff = newTotal - available // > 0 customer pays, < 0 shop gives back
  const payout = mode === 'refund' ? available : Math.max(0, -diff)
  const stale =
    items !== debouncedItems ||
    preview.isFetching ||
    (mode === 'exchange' && (lines !== debouncedLines || quote.isFetching))

  const resetForm = () => {
    setMode('refund')
    setMethod('cash')
    setAccount('')
    setQtys({})
    setConds({})
    setReason('')
    setLines([])
    setPayRef('')
    setUuid(newKey())
    create.reset()
    exchange.reset()
  }

  const onFind = async (e: FormEvent) => {
    e.preventDefault()
    if (!number.trim()) return
    setFinding(true)
    setFindError('')
    try {
      const found = await findBill(number)
      resetForm()
      setSaleId(String(found.id))
      setParams({ sale: String(found.id) }, { replace: true })
    } catch (error) {
      setFindError(errorMessage(error))
    } finally {
      setFinding(false)
    }
  }

  const setQty = (id: number, raw: string, allowDecimal: boolean, max: number) => {
    if (
      raw !== '' &&
      normalizeDecimalInput(raw, allowDecimal ? 3 : 0) === null &&
      !(allowDecimal && /^\d+\.$/.test(raw))
    )
      return
    if (Number(raw) > max) raw = String(max)
    setQtys((q) => ({ ...q, [id]: raw }))
  }

  const refundBody = {
    sale: s?.id ?? 0,
    items,
    refund_method: payout > 0 ? method : ('' as const),
    refund_account: payout > 0 && method === 'account' && account ? Number(account) : null,
    reason,
  }

  const submit = () => {
    if (!s || !items.length || stale) return
    if (mode === 'refund') {
      create.mutate(refundBody, {
        onSuccess: (ret) => {
          setDone({ ret })
          resetForm()
        },
      })
      return
    }
    exchange.mutate(
      {
        ...refundBody,
        new_sale: {
          uuid,
          items: cartItems(lines),
          bill_discount: '0',
          payments:
            diff > 0
              ? [
                  {
                    method: payMethod,
                    account: payMethod === 'cash' ? null : payAccount ? Number(payAccount) : null,
                    amount: fromPaisa(diff),
                    reference: payRef,
                  },
                ]
              : [],
          change_confirmed: false,
          note: '',
        },
      },
      {
        onSuccess: (result) => {
          setDone({ ret: result.return, sale: result.sale })
          resetForm()
        },
      },
    )
  }

  const error = create.error ?? exchange.error
  const accountsFor = (m: PaymentAccountType) =>
    (accounts.data ?? [])
      .filter((a) => a.is_active && a.account_type === m)
      .map((a) => ({ value: String(a.id), label: a.name }))

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div>
        <p className="text-sm font-semibold text-accent-text">Returns and exchange</p>
        <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Returns</h1>
      </div>

      <form onSubmit={onFind} className="flex flex-wrap gap-3">
        <Input
          className="min-w-56 flex-1"
          prefix={<Search className="size-4" aria-hidden />}
          placeholder="Bill number, e.g. S-MAIN-000123"
          aria-label="Bill number"
          value={number}
          onChange={(e) => setNumber(e.target.value)}
          error={findError || undefined}
          autoFocus
        />
        <Button type="submit" loading={finding}>
          Find bill
        </Button>
      </form>

      {saleId && sale.isPending && <Spinner />}
      {!saleId && (
        <EmptyState
          icon={<Undo2 className="size-8" />}
          title="Find the bill first"
          description="Type or scan the bill number from the customer's receipt."
        />
      )}

      {s && (
        <div className="grid gap-4 lg:grid-cols-[1fr_24rem]">
          <div className="space-y-4">
            <Card className="p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-mono text-lg font-bold">{s.number}</p>
                  <p className="text-sm text-muted">
                    {new Date(s.created_at).toLocaleString('en-PK', {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    })}{' '}
                    · {s.customer_name || 'Walk-in'} · total {formatMoney(s.total)}
                  </p>
                  {Number(s.balance_due) > 0 && (
                    <p className="text-sm font-semibold text-maroon dark:text-red-300">
                      Udhaar left {formatMoney(s.balance_due)} — the refund reduces it first.
                    </p>
                  )}
                </div>
                <Button asChild variant="ghost" size="sm">
                  <Link to={`/sales/${s.id}`}>Open bill</Link>
                </Button>
              </div>
              {s.status === 'voided' && (
                <p className="mt-2 rounded-lg bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
                  This bill is voided; nothing can be returned.
                </p>
              )}
            </Card>

            <Card className="overflow-hidden">
              <ul className="divide-y divide-line">
                {s.items.map((item) => {
                  const left = Number(item.quantity) - Number(item.returned_quantity)
                  const allowDecimal = item.allow_decimal
                  const cond = conds[item.id] ?? 'restock'
                  return (
                    <li key={item.id} className="flex flex-wrap items-center gap-3 p-3">
                      <div className="min-w-0 flex-1 basis-56">
                        <p className="truncate font-semibold">{item.product_name}</p>
                        <p className="text-xs text-muted">
                          {[item.size, item.color].filter(Boolean).join(' / ') || 'One size'} · sold{' '}
                          {formatQty(item.quantity, item.unit_short)} · paid {formatMoney(item.line_total)}
                          {Number(item.returned_quantity) > 0 &&
                            ` · returned ${formatQty(item.returned_quantity, item.unit_short)}`}
                        </p>
                      </div>
                      {left > 0 && s.status === 'completed' ? (
                        <>
                          <label className="flex h-10 w-28 items-center gap-1 rounded-lg border border-line bg-surface px-2 focus-within:border-thread">
                            <input
                              aria-label={`Return quantity of ${item.product_name} ${item.size} ${item.color}`}
                              inputMode={allowDecimal ? 'decimal' : 'numeric'}
                              placeholder="0"
                              value={qtys[item.id] ?? ''}
                              onChange={(e) => setQty(item.id, e.target.value, allowDecimal, left)}
                              className="num w-full bg-transparent text-right font-bold outline-none"
                            />
                            <span className="text-xs text-muted">/ {formatQty(String(left))}</span>
                          </label>
                          <Chips
                            label="Condition"
                            value={cond}
                            onChange={(c) => setConds((x) => ({ ...x, [item.id]: c }))}
                            options={[
                              { value: 'restock', label: 'To stock' },
                              { value: 'damaged', label: 'Damaged' },
                            ]}
                          />
                          <span className="num w-24 text-right font-bold">
                            {refundOf.get(item.id) ? formatMoney(refundOf.get(item.id)) : '—'}
                          </span>
                        </>
                      ) : (
                        <Badge>{left > 0 ? 'Cannot return' : 'All returned'}</Badge>
                      )}
                    </li>
                  )
                })}
              </ul>
            </Card>

            {mode === 'exchange' && (
              <Card className="space-y-3 p-4">
                <p className="font-semibold">New items</p>
                <ItemFinder
                  inputRef={finderRef}
                  onAdd={(row) =>
                    setLines((cur) => (cur.some((l) => l.variant === row.id) ? cur : [...cur, toLine(row)]))
                  }
                />
                {lines.length > 0 && (
                  <ul className="divide-y divide-line rounded-xl border border-line">
                    {lines.map((l) => (
                      <li key={l.key} className="flex items-center gap-3 p-3">
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-semibold">{l.name}</p>
                          <p className="truncate text-xs text-muted">
                            {l.detail} · {formatMoney(l.price)}
                            {l.allowDecimal ? `/${l.unit}` : ''}
                          </p>
                        </div>
                        <label className="flex h-10 w-24 items-center gap-1 rounded-lg border border-line bg-surface px-2 focus-within:border-thread">
                          <input
                            aria-label={`New quantity of ${l.name}`}
                            inputMode={l.allowDecimal ? 'decimal' : 'numeric'}
                            value={l.quantity}
                            placeholder="0"
                            onChange={(e) => {
                              const raw = e.target.value
                              if (
                                raw !== '' &&
                                normalizeDecimalInput(raw, l.allowDecimal ? 3 : 0) === null &&
                                !(l.allowDecimal && /^\d+\.$/.test(raw))
                              )
                                return
                              setLines((cur) =>
                                cur.map((x) => (x.key === l.key ? { ...x, quantity: raw } : x)),
                              )
                            }}
                            className="num w-full bg-transparent text-right font-bold outline-none"
                          />
                          <span className="text-xs text-muted">{l.unit}</span>
                        </label>
                        <button
                          type="button"
                          aria-label={`Remove ${l.name}`}
                          onClick={() => setLines(lines.filter((x) => x.key !== l.key))}
                          className="grid size-9 place-items-center rounded-lg text-muted hover:bg-maroon-light hover:text-maroon"
                        >
                          <Trash2 className="size-4" />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            )}
          </div>

          <div className="space-y-3">
            <Card className="space-y-3 p-4">
              <Tabs value={mode} onValueChange={(v) => setMode(v as 'refund' | 'exchange')}>
                <TabsList>
                  <TabsTrigger value="refund">
                    <Undo2 className="size-4" aria-hidden /> Refund
                  </TabsTrigger>
                  <TabsTrigger value="exchange">
                    <ArrowRightLeft className="size-4" aria-hidden /> Exchange
                  </TabsTrigger>
                </TabsList>
              </Tabs>
              <div className="space-y-1 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted">Returned items</span>
                  <span className="num font-semibold">
                    {preview.data && items.length ? formatMoney(preview.data.refund_total) : '—'}
                  </span>
                </div>
                {preview.data && Number(preview.data.udhaar_reduced) > 0 && items.length > 0 && (
                  <div className="flex justify-between">
                    <span className="text-muted">Udhaar reduced</span>
                    <span className="num">− {formatMoney(preview.data.udhaar_reduced)}</span>
                  </div>
                )}
                {mode === 'exchange' && (
                  <div className="flex justify-between">
                    <span className="text-muted">New items</span>
                    <span className="num font-semibold">
                      {lines.length ? formatMoney(fromPaisa(newTotal)) : '—'}
                    </span>
                  </div>
                )}
                <div className="flex items-end justify-between border-t border-line pt-2">
                  <span className="font-semibold">
                    {mode === 'exchange' && diff > 0 ? 'Customer pays' : 'Give back'}
                  </span>
                  <span className={cn('num text-2xl font-extrabold', stale && 'opacity-50')}>
                    {formatMoney(fromPaisa(mode === 'exchange' && diff > 0 ? diff : payout))}
                  </span>
                </div>
              </div>
              {preview.data?.late && items.length > 0 && (
                <p className="rounded-lg bg-thread/15 px-3 py-2 text-sm">
                  Older than {me.store.return_days_limit} days — allowed because you are a manager.
                </p>
              )}
              {preview.error && items.length > 0 && (
                <p
                  role="alert"
                  className="rounded-lg bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon"
                >
                  {errorMessage(preview.error)}
                </p>
              )}

              {payout > 0 && (
                <RefundChoice
                  method={method}
                  account={account}
                  onChange={(m, a) => {
                    setMethod(m)
                    setAccount(a)
                  }}
                />
              )}
              {mode === 'exchange' && diff > 0 && (
                <div className="space-y-2">
                  <Chips
                    label="Customer pays with"
                    value={payMethod}
                    onChange={(m) => {
                      setPayMethod(m)
                      const opts = accountsFor(m)
                      setPayAccount(opts.length === 1 ? opts[0].value : '')
                    }}
                    options={PAY_METHODS.map((m) => ({ value: m, label: METHOD_LABELS[m] }))}
                  />
                  {payMethod !== 'cash' && (
                    <div className="grid grid-cols-2 gap-2">
                      <Select
                        aria-label="Account"
                        value={payAccount}
                        onChange={(e) => setPayAccount(e.target.value)}
                        options={[{ value: '', label: 'Account…' }, ...accountsFor(payMethod)]}
                      />
                      <Input
                        aria-label="Reference"
                        placeholder="TID"
                        value={payRef}
                        onChange={(e) => setPayRef(e.target.value)}
                      />
                    </div>
                  )}
                </div>
              )}
              <Input
                aria-label="Reason"
                placeholder="Reason (e.g. size too small)"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
              {error && (
                <p
                  role="alert"
                  className="rounded-lg bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon"
                >
                  {errorMessage(error)}
                </p>
              )}
              <Button
                className="h-12 w-full"
                loading={create.isPending || exchange.isPending}
                disabled={
                  !items.length ||
                  stale ||
                  !!preview.error ||
                  (mode === 'exchange' && (!lines.length || !quote.data || !!quote.error))
                }
                onClick={submit}
              >
                {mode === 'refund' ? 'Save return' : 'Save exchange'}
              </Button>
            </Card>
          </div>
        </div>
      )}

      <RecentReturns />

      <Modal
        open={done !== null}
        onOpenChange={(o) => !o && setDone(null)}
        title={done ? `Return ${done.ret.number} saved` : ''}
        className="sm:max-w-2xl"
      >
        {done && <SlipView ret={done.ret} newSale={done.sale} onClose={() => setDone(null)} />}
      </Modal>
    </div>
  )
}
