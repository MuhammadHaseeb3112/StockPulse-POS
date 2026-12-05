import { CircleX, Minus, PauseCircle, Plus, ScanBarcode, Trash2, UserRound, Wallet } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'
import { Badge, Button, Card, Input, Modal, Select, Spinner, toast } from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { useCustomerSearch } from '@/features/customers/api'
import { usePaymentAccounts } from '@/features/settings/api'
import { cn } from '@/lib/cn'
import { errorMessage } from '@/lib/errors'
import { session } from '@/lib/session'
import { formatMoney, formatQty, fromPaisa, normalizeDecimalInput, toPaisa } from '@/lib/money'
import {
  METHOD_LABELS,
  type Customer,
  type PaymentMethod,
  type QuoteLine,
  type Sale,
  type StockRow,
} from '@/lib/types'
import {
  cartItems,
  useCreateSale,
  useDropHeld,
  useHeld,
  useHold,
  useQuote,
  type CartLine,
  type CartPayment,
  type HeldCart,
} from '../api'
import { getVoucher } from '@/features/returns/api'
import { BillActions } from '../components/BillActions'
import { ItemFinder } from '../components/ItemFinder'
import { newKey, toLine } from '../cart'
import { useDebounced } from '../useDebounced'

const METHODS: PaymentMethod[] = ['cash', 'jazzcash', 'easypaisa', 'bank', 'card', 'voucher']

function inDays(days: number) {
  const d = new Date()
  d.setDate(d.getDate() + days)
  return d.toLocaleDateString('en-CA') // YYYY-MM-DD in local time
}

// ---------------------------------------------------------------- customer

type CustomerState = { customer: Customer | null; name: string; phone: string }

function CustomerBox({ value, onChange }: { value: CustomerState; onChange: (v: CustomerState) => void }) {
  const [term, setTerm] = useState('')
  const search = useCustomerSearch(term)
  const results = search.data?.results ?? []
  if (value.customer) {
    const c = value.customer
    return (
      <div className="flex items-start justify-between gap-2 rounded-xl bg-surface-2 p-3">
        <div className="min-w-0">
          <p className="truncate font-semibold">{c.name}</p>
          <p className="num text-sm text-muted">{c.phone}</p>
          {Number(c.balance) > 0 && (
            <p className="text-sm font-semibold text-maroon dark:text-red-300">
              Udhaar {formatMoney(c.balance)}
            </p>
          )}
        </div>
        <button
          type="button"
          aria-label="Remove customer"
          onClick={() => onChange({ customer: null, name: '', phone: '' })}
          className="grid size-9 place-items-center rounded-lg text-muted hover:bg-surface"
        >
          <CircleX className="size-5" />
        </button>
      </div>
    )
  }
  return (
    <div className="space-y-2">
      <div className="relative">
        <Input
          aria-label="Find customer"
          placeholder="Find customer by name or mobile"
          prefix={<UserRound className="size-4" aria-hidden />}
          value={term}
          onChange={(e) => setTerm(e.target.value)}
        />
        {term.trim().length >= 2 && results.length > 0 && (
          <ul
            role="listbox"
            className="absolute inset-x-0 top-12 z-20 rounded-xl border border-line bg-surface p-1 shadow-(--shadow-lift)"
          >
            {results.map((c) => (
              <li key={c.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={false}
                  onClick={() => {
                    onChange({ customer: c, name: '', phone: '' })
                    setTerm('')
                  }}
                  className="flex w-full justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm hover:bg-surface-2"
                >
                  <span>
                    <span className="font-semibold">{c.name}</span>{' '}
                    <span className="num text-muted">{c.phone}</span>
                  </span>
                  {Number(c.balance) > 0 && (
                    <span className="num text-maroon dark:text-red-300">{formatMoney(c.balance)}</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="grid grid-cols-2 gap-2">
        <Input
          aria-label="New customer name"
          placeholder="Name"
          value={value.name}
          onChange={(e) => onChange({ ...value, name: e.target.value })}
        />
        <Input
          aria-label="New customer mobile"
          placeholder="Mobile 03…"
          inputMode="tel"
          value={value.phone}
          onChange={(e) => onChange({ ...value, phone: e.target.value })}
        />
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- voucher

function VoucherField({ value, onChange }: { value: string; onChange: (code: string) => void }) {
  const [info, setInfo] = useState<string | null>(null)
  const [bad, setBad] = useState(false)
  const check = async () => {
    if (!value.trim()) return
    try {
      const v = await getVoucher(value)
      setBad(!v.is_active || Number(v.balance) <= 0)
      setInfo(
        `${v.code}: ${formatMoney(v.balance)} left${v.customer_name ? ` · ${v.customer_name}` : ''}${v.expires_at ? ` · until ${v.expires_at}` : ''}`,
      )
    } catch (error) {
      setBad(true)
      setInfo(errorMessage(error))
    }
  }
  return (
    <div className="space-y-1">
      <div className="flex gap-2">
        <Input
          aria-label="Voucher code"
          placeholder="Voucher code"
          className="flex-1"
          value={value}
          onChange={(e) => {
            onChange(e.target.value.toUpperCase())
            setInfo(null)
          }}
          onBlur={check}
        />
        <Button type="button" variant="secondary" onClick={check}>
          Check
        </Button>
      </div>
      {info && (
        <p
          className={cn(
            'text-xs font-semibold',
            bad ? 'text-maroon dark:text-red-300' : 'text-fern dark:text-emerald-300',
          )}
        >
          {info}
        </p>
      )}
    </div>
  )
}

// ---------------------------------------------------------------- held bills

function HeldList({ onResume, onClose }: { onResume: (cart: HeldCart) => void; onClose: () => void }) {
  const held = useHeld()
  const drop = useDropHeld()
  if (held.isPending) return <Spinner />
  if (!held.data?.length) return <p className="text-sm text-muted">No bills on hold.</p>
  return (
    <ul className="divide-y divide-line rounded-xl border border-line">
      {held.data.map((h) => (
        <li key={h.id} className="flex items-center gap-3 p-3">
          <div className="min-w-0 flex-1">
            <p className="truncate font-semibold">{h.label || `${h.cart.lines.length} item(s)`}</p>
            <p className="text-xs text-muted">
              {h.cashier_name} · {new Date(h.created_at).toLocaleTimeString('en-PK', { timeStyle: 'short' })}{' '}
              · {h.cart.lines.length} item(s)
            </p>
          </div>
          <Button
            size="sm"
            onClick={() =>
              drop.mutate(h.id, {
                onSuccess: () => {
                  onResume(h.cart)
                  onClose()
                },
              })
            }
          >
            Resume
          </Button>
          <button
            type="button"
            aria-label="Delete held bill"
            onClick={() => drop.mutate(h.id)}
            className="grid size-9 place-items-center rounded-lg text-muted hover:bg-maroon-light hover:text-maroon"
          >
            <Trash2 className="size-4" />
          </button>
        </li>
      ))}
    </ul>
  )
}

// ---------------------------------------------------------------- page

const EMPTY_CUSTOMER: CustomerState = { customer: null, name: '', phone: '' }

function cashRow(amount = ''): CartPayment {
  return { key: newKey(), method: 'cash', account: null, amount, reference: '' }
}

export default function PosPage() {
  const me = useCurrentUser()
  const accounts = usePaymentAccounts()
  const finderRef = useRef<HTMLInputElement>(null)
  const [lines, setLines] = useState<CartLine[]>([])
  const [billDiscount, setBillDiscount] = useState('')
  const [cust, setCust] = useState<CustomerState>(EMPTY_CUSTOMER)
  const [payments, setPayments] = useState<CartPayment[]>([cashRow()])
  const [dueDate, setDueDate] = useState(inDays(7))
  const [note, setNote] = useState('')
  const [uuid, setUuid] = useState(newKey)
  const [confirmChange, setConfirmChange] = useState(false)
  const [done, setDone] = useState<Sale | null>(null)
  const [dialog, setDialog] = useState<'hold' | 'held' | null>(null)
  const [holdLabel, setHoldLabel] = useState('')
  const create = useCreateSale()
  const hold = useHold()
  const held = useHeld()

  const debouncedLines = useDebounced(lines, 250)
  const debouncedDiscount = useDebounced(billDiscount, 250)
  const quote = useQuote(debouncedLines, debouncedDiscount)
  const priced = useMemo(() => {
    const keys = debouncedLines.filter((l) => Number(l.quantity) > 0).map((l) => l.key)
    const map = new Map<string, QuoteLine>()
    quote.data?.lines.forEach((line, i) => map.set(keys[i], line))
    return map
  }, [quote.data, debouncedLines])

  const totalPaisa = lines.length && quote.data ? toPaisa(quote.data.total) : 0
  const receivedPaisa = payments.reduce((sum, p) => sum + toPaisa(p.amount), 0)
  const changePaisa = Math.max(0, receivedPaisa - totalPaisa)
  const udhaarPaisa = Math.max(0, totalPaisa - receivedPaisa)
  const stale = lines !== debouncedLines || billDiscount !== debouncedDiscount || quote.isFetching

  const reset = useCallback(() => {
    setLines([])
    setBillDiscount('')
    setCust(EMPTY_CUSTOMER)
    setPayments([cashRow()])
    setDueDate(inDays(7))
    setNote('')
    setUuid(newKey())
    create.reset()
    finderRef.current?.focus()
  }, [create])

  const addRow = (row: StockRow) => {
    setLines((current) => {
      const existing = current.find((l) => l.variant === row.id)
      if (existing && !existing.allowDecimal) {
        return current.map((l) =>
          l.key === existing.key ? { ...l, quantity: String((Number(l.quantity) || 0) + 1) } : l,
        )
      }
      if (existing) return current
      return [...current, toLine(row)]
    })
  }

  const setLine = (key: string, patch: Partial<CartLine>) =>
    setLines((current) => current.map((l) => (l.key === key ? { ...l, ...patch } : l)))

  const setQty = (line: CartLine, raw: string) => {
    if (
      raw !== '' &&
      normalizeDecimalInput(raw, line.allowDecimal ? 3 : 0) === null &&
      !(line.allowDecimal && /^\d+\.$/.test(raw))
    )
      return
    setLine(line.key, { quantity: raw })
  }

  const setMoney = (raw: string, apply: (v: string) => void) => {
    if (raw !== '' && normalizeDecimalInput(raw, 2) === null && !/^\d+\.$/.test(raw)) return
    apply(raw)
  }

  const submit = (changeConfirmed: boolean) => {
    if (!lines.length || !quote.data || stale) return
    if (changePaisa > 0 && !changeConfirmed) {
      setConfirmChange(true)
      return
    }
    create.mutate(
      {
        uuid,
        items: cartItems(lines),
        bill_discount: billDiscount || '0',
        payments: payments
          .filter((p) => toPaisa(p.amount) > 0)
          .map((p) => ({
            method: p.method,
            account: p.method === 'voucher' ? null : p.account,
            amount: fromPaisa(toPaisa(p.amount)),
            reference: p.reference,
            voucher_code: p.method === 'voucher' ? (p.voucherCode ?? '') : '',
          })),
        change_confirmed: changeConfirmed,
        customer: cust.customer?.id ?? null,
        customer_name: cust.customer ? '' : cust.name,
        customer_phone: cust.customer ? '' : cust.phone,
        due_date: udhaarPaisa > 0 ? dueDate : null,
        note,
      },
      {
        onSuccess: (sale) => {
          setConfirmChange(false)
          setDone(sale)
          setLines([])
          setBillDiscount('')
          setCust(EMPTY_CUSTOMER)
          setPayments([cashRow()])
          setDueDate(inDays(7))
          setNote('')
          setUuid(newKey())
        },
        onError: () => setConfirmChange(false),
      },
    )
  }

  // Keyboard: F2 = scan box, F9 = save bill.
  const submitRef = useRef(submit)
  useEffect(() => {
    submitRef.current = submit
  })
  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'F2') {
        e.preventDefault()
        finderRef.current?.focus()
      } else if (e.key === 'F9') {
        e.preventDefault()
        submitRef.current(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const activeAccounts = (accounts.data ?? []).filter((a) => a.is_active)
  const accountOptions = (method: PaymentMethod) =>
    activeAccounts
      .filter((a) => a.account_type === method)
      .map((a) => ({ value: String(a.id), label: a.name }))

  const setPayment = (key: string, patch: Partial<CartPayment>) =>
    setPayments((current) => current.map((p) => (p.key === key ? { ...p, ...patch } : p)))

  const exact = () => {
    const others = payments.slice(1).reduce((sum, p) => sum + toPaisa(p.amount), 0)
    setPayment(payments[0].key, { amount: fromPaisa(Math.max(0, totalPaisa - others)) })
  }

  const holdCart = () =>
    hold.mutate(
      {
        label: holdLabel.trim() || cust.customer?.name || cust.name || '',
        cart: {
          lines,
          billDiscount,
          customerName: cust.customer?.name ?? cust.name,
          customerPhone: cust.customer?.phone ?? cust.phone,
        },
      },
      {
        onSuccess: () => {
          toast('Bill put on hold.')
          setDialog(null)
          setHoldLabel('')
          reset()
        },
      },
    )

  const resume = (cart: HeldCart) => {
    setLines(cart.lines.map((l) => ({ ...l, key: newKey() })))
    setBillDiscount(cart.billDiscount)
    setCust({ customer: null, name: cart.customerName, phone: cart.customerPhone })
    setPayments([cashRow()])
    setUuid(newKey())
  }

  const saveLabel =
    udhaarPaisa > 0 && lines.length
      ? `Save · udhaar ${formatMoney(fromPaisa(udhaarPaisa))}`
      : changePaisa > 0
        ? `Save · change ${formatMoney(fromPaisa(changePaisa))}`
        : 'Save bill'

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-accent-text">
            {me.branches.find((b) => b.id === Number(session.getBranchId()))?.name ?? me.store.name}
          </p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Billing</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setDialog('held')}>
            Held bills {held.data?.length ? <Badge tone="partial">{held.data.length}</Badge> : null}
          </Button>
          <Button variant="secondary" disabled={!lines.length} onClick={() => setDialog('hold')}>
            <PauseCircle className="size-4" aria-hidden /> Hold
          </Button>
          <Button variant="ghost" disabled={!lines.length} onClick={reset}>
            New bill
          </Button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_24rem]">
        {/* Cart */}
        <div className="space-y-3">
          <ItemFinder onAdd={addRow} inputRef={finderRef} />
          <Card className="overflow-hidden">
            {lines.length === 0 ? (
              <div className="grid place-items-center gap-2 px-6 py-16 text-center text-muted">
                <ScanBarcode className="size-10" aria-hidden />
                <p className="font-semibold text-text">Scan the first item</p>
                <p className="text-sm">F2 = scan box · F9 = save bill</p>
              </div>
            ) : (
              <ul className="divide-y divide-line">
                {lines.map((line, i) => {
                  const over = Number(line.quantity) > Number(line.stock)
                  const quoted = priced.get(line.key)
                  return (
                    <li
                      key={line.key}
                      className="flex flex-wrap items-center gap-2 p-3 sm:flex-nowrap sm:gap-3"
                    >
                      <span className="hidden w-5 text-sm text-muted sm:block">{i + 1}</span>
                      <div className="min-w-0 flex-1 basis-[calc(100%-3rem)] sm:basis-auto">
                        <p className="truncate font-semibold">{line.name}</p>
                        <p className="truncate text-xs text-muted">
                          {line.detail} · {formatMoney(line.price)}
                          {line.allowDecimal ? `/${line.unit}` : ''}
                        </p>
                        {quoted?.promotion_name && Number(quoted.promotion_discount) > 0 && (
                          <Badge tone="promo" className="mt-1 normal-case">
                            {quoted.promotion_name} · −{formatMoney(quoted.promotion_discount)}
                          </Badge>
                        )}
                        {over && (
                          <p className="text-xs font-semibold text-maroon dark:text-red-300">
                            Only {formatQty(line.stock, line.unit)} in stock
                          </p>
                        )}
                      </div>
                      <button
                        type="button"
                        aria-label={`Remove ${line.name}`}
                        onClick={() => setLines(lines.filter((l) => l.key !== line.key))}
                        className="grid size-9 shrink-0 place-items-center rounded-lg text-muted hover:bg-maroon-light hover:text-maroon sm:order-last"
                      >
                        <Trash2 className="size-4" />
                      </button>
                      <div className="flex items-center gap-1">
                        {!line.allowDecimal && (
                          <button
                            type="button"
                            aria-label={`Less ${line.name}`}
                            onClick={() =>
                              setLine(line.key, {
                                quantity: String(Math.max(1, (Number(line.quantity) || 1) - 1)),
                              })
                            }
                            className="grid size-9 place-items-center rounded-lg border border-line"
                          >
                            <Minus className="size-4" />
                          </button>
                        )}
                        <label className="flex h-10 w-20 items-center gap-1 rounded-lg border border-line bg-surface px-2 focus-within:border-thread sm:w-24">
                          <input
                            aria-label={`Quantity of ${line.name}`}
                            inputMode={line.allowDecimal ? 'decimal' : 'numeric'}
                            value={line.quantity}
                            placeholder={line.allowDecimal ? '0.000' : '1'}
                            onChange={(e) => setQty(line, e.target.value)}
                            autoFocus={line.allowDecimal && !line.quantity}
                            className={cn(
                              'num w-full bg-transparent text-right font-bold outline-none',
                              !line.quantity && 'placeholder:text-maroon',
                            )}
                          />
                          <span className="text-xs text-muted">{line.unit}</span>
                        </label>
                        {!line.allowDecimal && (
                          <button
                            type="button"
                            aria-label={`More ${line.name}`}
                            onClick={() =>
                              setLine(line.key, { quantity: String((Number(line.quantity) || 0) + 1) })
                            }
                            className="grid size-9 place-items-center rounded-lg border border-line"
                          >
                            <Plus className="size-4" />
                          </button>
                        )}
                      </div>
                      <label className="flex h-10 w-20 items-center gap-1 rounded-lg border border-line bg-surface px-2 focus-within:border-thread sm:w-24">
                        <span className="text-xs text-muted">−Rs</span>
                        <input
                          aria-label={`Discount on ${line.name}`}
                          inputMode="decimal"
                          placeholder="0"
                          value={line.discount}
                          onChange={(e) =>
                            setMoney(e.target.value, (v) => setLine(line.key, { discount: v }))
                          }
                          className="num w-full bg-transparent text-right outline-none"
                        />
                      </label>
                      <p className="num ml-auto w-24 text-right font-bold sm:ml-0">
                        {quoted ? formatMoney(quoted.line_total) : '—'}
                      </p>
                    </li>
                  )
                })}
              </ul>
            )}
          </Card>
        </div>

        {/* Checkout */}
        <div className="space-y-3">
          <Card className="space-y-2 p-4">
            <div className="flex justify-between text-sm">
              <span className="text-muted">Items</span>
              <span className="num">{lines.length}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-muted">Subtotal</span>
              <span className="num">
                {quote.data && lines.length ? formatMoney(quote.data.subtotal) : '—'}
              </span>
            </div>
            <label className="flex items-center justify-between gap-3 text-sm">
              <span className="text-muted">Bill discount</span>
              {/* Phones and tablets: 44px tall so the box is easy to tap. Desktop stays as it was. */}
              <span className="flex h-11 w-32 items-center gap-1 rounded-lg border border-line bg-surface px-2 focus-within:border-thread lg:h-9">
                <span className="text-xs text-muted">Rs</span>
                <input
                  aria-label="Bill discount"
                  inputMode="decimal"
                  placeholder="0"
                  value={billDiscount}
                  onChange={(e) => setMoney(e.target.value, setBillDiscount)}
                  className="num h-full w-full bg-transparent text-right outline-none"
                />
              </span>
            </label>
            {quote.data && Number(quote.data.discount_total) > 0 && lines.length > 0 && (
              <div className="flex justify-between text-sm">
                <span className="text-muted">Total discount</span>
                <span className="num">− {formatMoney(quote.data.discount_total)}</span>
              </div>
            )}
            {quote.data && Number(quote.data.tax_total) > 0 && lines.length > 0 && (
              <div className="flex justify-between text-sm">
                <span className="text-muted">
                  Sales tax{me.store.prices_include_tax ? ' (included)' : ''}
                </span>
                <span className="num">{formatMoney(quote.data.tax_total)}</span>
              </div>
            )}
            <div className="flex items-end justify-between border-t border-line pt-2">
              <span className="font-semibold">Total</span>
              <span className={cn('num text-3xl font-extrabold', stale && 'opacity-50')}>
                {!lines.length
                  ? formatMoney('0')
                  : quote.data && !quote.error
                    ? formatMoney(quote.data.total)
                    : '—'}
              </span>
            </div>
            {quote.error && lines.length > 0 && (
              <p
                role="alert"
                className="rounded-lg bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon"
              >
                {errorMessage(quote.error)}
              </p>
            )}
          </Card>

          <Card className="space-y-3 p-4">
            <p className="flex items-center gap-2 text-sm font-semibold">
              <UserRound className="size-4" aria-hidden /> Customer{' '}
              <span className="font-normal text-muted">(needed for udhaar)</span>
            </p>
            <CustomerBox value={cust} onChange={setCust} />
          </Card>

          <Card className="space-y-3 p-4">
            <div className="flex items-center justify-between">
              <p className="flex items-center gap-2 text-sm font-semibold">
                <Wallet className="size-4" aria-hidden /> Payment
              </p>
              <Button size="sm" variant="ghost" onClick={exact} disabled={!totalPaisa}>
                Exact amount
              </Button>
            </div>
            {payments.map((p, i) => (
              <div key={p.key} className="space-y-2 rounded-xl border border-line p-2">
                <div
                  className="flex flex-wrap gap-1"
                  role="radiogroup"
                  aria-label={`Payment ${i + 1} method`}
                >
                  {METHODS.map((m) => (
                    <button
                      key={m}
                      type="button"
                      role="radio"
                      aria-checked={p.method === m}
                      onClick={() => {
                        const options = accountOptions(m)
                        setPayment(p.key, {
                          method: m,
                          account:
                            m === 'cash' || m === 'voucher'
                              ? null
                              : options.length === 1
                                ? Number(options[0].value)
                                : null,
                        })
                      }}
                      className={cn(
                        // At least 40px tall on phones and tablets; compact on desktop.
                        'min-h-10 rounded-lg px-3 py-1.5 text-xs font-semibold lg:min-h-0 lg:px-2.5',
                        p.method === m
                          ? 'bg-ink text-linen dark:bg-thread dark:text-ink'
                          : 'bg-surface-2 text-muted',
                      )}
                    >
                      {METHOD_LABELS[m]}
                    </button>
                  ))}
                  {payments.length > 1 && (
                    <button
                      type="button"
                      aria-label="Remove payment"
                      onClick={() => setPayments(payments.filter((x) => x.key !== p.key))}
                      className="ml-auto grid size-10 place-items-center rounded-lg text-muted hover:text-maroon lg:size-7"
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  )}
                </div>
                <label className="flex h-11 items-center gap-2 rounded-xl border border-line bg-surface px-3 focus-within:border-thread">
                  <span className="text-sm text-muted">Rs</span>
                  <input
                    aria-label={`Amount ${i + 1}`}
                    inputMode="decimal"
                    placeholder="0"
                    value={p.amount}
                    onChange={(e) => setMoney(e.target.value, (v) => setPayment(p.key, { amount: v }))}
                    className="num w-full bg-transparent text-right text-lg font-bold outline-none"
                  />
                </label>
                {p.method === 'voucher' && (
                  <VoucherField
                    value={p.voucherCode ?? ''}
                    onChange={(code) => setPayment(p.key, { voucherCode: code })}
                  />
                )}
                {p.method !== 'cash' && p.method !== 'voucher' && (
                  <div className="grid grid-cols-2 gap-2">
                    <Select
                      aria-label="Account"
                      value={p.account ? String(p.account) : ''}
                      onChange={(e) =>
                        setPayment(p.key, { account: e.target.value ? Number(e.target.value) : null })
                      }
                      options={[{ value: '', label: 'Account…' }, ...accountOptions(p.method)]}
                    />
                    <Input
                      aria-label="Reference"
                      placeholder="TID / last digits"
                      value={p.reference}
                      onChange={(e) => setPayment(p.key, { reference: e.target.value })}
                    />
                  </div>
                )}
                {p.method !== 'cash' && p.method !== 'voucher' && accountOptions(p.method).length === 0 && (
                  <p className="text-xs text-muted">
                    No {METHOD_LABELS[p.method]} account yet.{' '}
                    {me.permissions.is_owner ? (
                      <Link to="/settings/payment-accounts" className="underline">
                        Add one
                      </Link>
                    ) : (
                      'Ask the owner to add one.'
                    )}
                  </p>
                )}
              </div>
            ))}
            {payments.length < 4 && (
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setPayments([...payments, { ...cashRow(), method: 'jazzcash' }])}
              >
                <Plus className="size-4" aria-hidden /> Split payment
              </Button>
            )}
            <div className="space-y-1 border-t border-line pt-2 text-sm">
              <div className="flex justify-between">
                <span className="text-muted">Received</span>
                <span className="num font-semibold">{formatMoney(fromPaisa(receivedPaisa))}</span>
              </div>
              {changePaisa > 0 && (
                <div className="flex justify-between text-base font-bold text-fern dark:text-emerald-300">
                  <span>Change (cash)</span>
                  <span className="num">{formatMoney(fromPaisa(changePaisa))}</span>
                </div>
              )}
              {udhaarPaisa > 0 && lines.length > 0 && (
                <div className="flex justify-between text-base font-bold text-maroon dark:text-red-300">
                  <span>Udhaar</span>
                  <span className="num">{formatMoney(fromPaisa(udhaarPaisa))}</span>
                </div>
              )}
            </div>
            {udhaarPaisa > 0 && lines.length > 0 && (
              <Input
                label="Udhaar due date"
                type="date"
                min={inDays(0)}
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
              />
            )}
            <Input
              aria-label="Note"
              placeholder="Note (optional)"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            {create.error && (
              <p
                role="alert"
                className="rounded-lg bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon"
              >
                {errorMessage(create.error)}
              </p>
            )}
            <Button
              className="h-14 w-full text-base"
              loading={create.isPending}
              disabled={!lines.length || !quote.data || stale || !!quote.error}
              onClick={() => submit(false)}
            >
              {saveLabel} <span className="ml-1 text-xs opacity-70">F9</span>
            </Button>
          </Card>
        </div>
      </div>

      <Modal open={confirmChange} onOpenChange={setConfirmChange} title="Give change">
        <p className="text-lg">
          Return <span className="num font-extrabold">{formatMoney(fromPaisa(changePaisa))}</span> cash to the
          customer?
        </p>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirmChange(false)}>
            Back
          </Button>
          <Button autoFocus loading={create.isPending} onClick={() => submit(true)}>
            Yes, save bill
          </Button>
        </div>
      </Modal>

      <Modal open={dialog === 'hold'} onOpenChange={(o) => !o && setDialog(null)} title="Hold this bill">
        <div className="space-y-4">
          <Input
            label="Name to find it later (optional)"
            placeholder="e.g. lady in red dupatta"
            value={holdLabel}
            onChange={(e) => setHoldLabel(e.target.value)}
            autoFocus
          />
          {hold.error && <p className="text-sm font-semibold text-maroon">{errorMessage(hold.error)}</p>}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setDialog(null)}>
              Cancel
            </Button>
            <Button loading={hold.isPending} onClick={holdCart}>
              Hold
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={dialog === 'held'} onOpenChange={(o) => !o && setDialog(null)} title="Held bills">
        {dialog === 'held' && (
          <HeldList
            onClose={() => setDialog(null)}
            onResume={(cart) => {
              if (lines.length) toast('The open bill was replaced by the held bill.')
              resume(cart)
            }}
          />
        )}
      </Modal>

      <Modal
        open={done !== null}
        onOpenChange={(o) => {
          if (!o) {
            setDone(null)
            finderRef.current?.focus()
          }
        }}
        title={done ? `Bill ${done.number} saved` : ''}
      >
        {done && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 text-center">
              <div className="rounded-xl bg-surface-2 p-3">
                <p className="text-sm text-muted">Total</p>
                <p className="num text-2xl font-extrabold">{formatMoney(done.total)}</p>
              </div>
              {Number(done.change_given) > 0 ? (
                <div className="rounded-xl bg-fern-light p-3 text-fern">
                  <p className="text-sm">Change (cash)</p>
                  <p className="num text-2xl font-extrabold">{formatMoney(done.change_given)}</p>
                </div>
              ) : Number(done.balance_due) > 0 ? (
                <div className="rounded-xl bg-maroon-light p-3 text-maroon">
                  <p className="text-sm">Udhaar · due {done.due_date}</p>
                  <p className="num text-2xl font-extrabold">{formatMoney(done.balance_due)}</p>
                </div>
              ) : (
                <div className="rounded-xl bg-fern-light p-3 text-fern">
                  <p className="text-sm">Paid</p>
                  <p className="num text-2xl font-extrabold">{formatMoney(done.paid_total)}</p>
                </div>
              )}
            </div>
            <BillActions sale={done} store={me.store} />
            <div className="flex justify-between gap-2 border-t border-line pt-3">
              <Button asChild variant="ghost">
                <Link to={`/sales/${done.id}`}>Open bill</Link>
              </Button>
              <Button
                autoFocus
                onClick={() => {
                  setDone(null)
                  finderRef.current?.focus()
                }}
              >
                New bill
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
