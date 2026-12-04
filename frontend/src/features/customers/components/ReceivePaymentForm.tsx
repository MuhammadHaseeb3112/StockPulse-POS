import { Paperclip } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button, Input, MoneyInput, Select, toast } from '@/components/ui'
import { usePaymentAccounts } from '@/features/settings/api'
import { errorMessage, fieldError } from '@/lib/errors'
import { formatMoney } from '@/lib/money'
import { METHOD_LABELS, type Customer, type PaymentMethod } from '@/lib/types'
import { useCustomerBills, useReceivePayment } from '../api'

const METHODS: PaymentMethod[] = ['cash', 'jazzcash', 'easypaisa', 'bank', 'card']

/** Vasooli: money for old udhaar. Goes to the chosen bill, or the oldest bills first. */
export function ReceivePaymentForm({
  customer,
  saleId,
  onDone,
}: {
  customer: Customer
  saleId?: number
  onDone: () => void
}) {
  const receive = useReceivePayment(customer.id)
  const accounts = usePaymentAccounts()
  const bills = useCustomerBills(customer.id, true)
  const [sale, setSale] = useState(saleId ? String(saleId) : '')
  const [amount, setAmount] = useState('')
  const [method, setMethod] = useState<PaymentMethod>('cash')
  const [account, setAccount] = useState('')
  const [reference, setReference] = useState('')
  const [note, setNote] = useState('')
  const [slip, setSlip] = useState<File | null>(null)

  const open = bills.data?.results ?? []
  const chosen = open.find((b) => String(b.id) === sale)
  const max = chosen ? chosen.balance_due : customer.balance
  const options = (accounts.data ?? []).filter((a) => a.is_active && a.account_type === method)

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    receive.mutate(
      {
        amount,
        method,
        account: method === 'cash' ? null : account ? Number(account) : null,
        reference,
        sale: sale ? Number(sale) : null,
        note,
        slip,
      },
      {
        onSuccess: (payment) => {
          toast(`${payment.number}: ${formatMoney(payment.amount)} received.`)
          onDone()
        },
      },
    )
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <div className="rounded-xl bg-surface-2 p-3 text-sm">
        <p className="font-semibold">{customer.name}</p>
        <p className="text-muted">
          Total udhaar{' '}
          <span className="num font-bold text-maroon dark:text-red-300">{formatMoney(customer.balance)}</span>
        </p>
      </div>
      <Select
        label="Pay against"
        value={sale}
        onChange={(e) => setSale(e.target.value)}
        options={[
          { value: '', label: 'Oldest bills first' },
          ...open.map((b) => ({
            value: String(b.id),
            label: `${b.number} · due ${formatMoney(b.balance_due)}${b.due_date ? ` · ${b.due_date}` : ''}`,
          })),
        ]}
      />
      <div className="flex items-end gap-2">
        <MoneyInput
          className="flex-1"
          label="Amount"
          value={amount}
          onValueChange={setAmount}
          error={fieldError(receive.error, 'amount')}
          autoFocus
        />
        <Button type="button" variant="secondary" onClick={() => setAmount(max)}>
          Full {formatMoney(max)}
        </Button>
      </div>
      <div className="flex flex-wrap gap-1" role="radiogroup" aria-label="Method">
        {METHODS.map((m) => (
          <button
            key={m}
            type="button"
            role="radio"
            aria-checked={method === m}
            onClick={() => {
              setMethod(m)
              const opts = (accounts.data ?? []).filter((a) => a.is_active && a.account_type === m)
              setAccount(opts.length === 1 ? String(opts[0].id) : '')
            }}
            className={
              method === m
                ? 'rounded-lg bg-ink px-3 py-2 text-sm font-semibold text-linen dark:bg-thread dark:text-ink'
                : 'rounded-lg bg-surface-2 px-3 py-2 text-sm font-semibold text-muted'
            }
          >
            {METHOD_LABELS[m]}
          </button>
        ))}
      </div>
      {method !== 'cash' && (
        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Account"
            value={account}
            onChange={(e) => setAccount(e.target.value)}
            options={[
              { value: '', label: 'Choose…' },
              ...options.map((a) => ({ value: String(a.id), label: a.name })),
            ]}
          />
          <Input
            label="Reference"
            placeholder="TID / last digits"
            value={reference}
            onChange={(e) => setReference(e.target.value)}
          />
        </div>
      )}
      <Input label="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
      <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-accent-text">
        <Paperclip className="size-4" aria-hidden />
        {slip ? slip.name : 'Attach slip photo (optional)'}
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp,application/pdf"
          className="sr-only"
          onChange={(e) => setSlip(e.target.files?.[0] ?? null)}
        />
      </label>
      {receive.error && !fieldError(receive.error, 'amount') && (
        <p role="alert" className="text-sm font-semibold text-maroon">
          {errorMessage(receive.error)}
        </p>
      )}
      <div className="flex justify-end">
        <Button type="submit" loading={receive.isPending} disabled={!amount}>
          Receive {amount ? formatMoney(amount) : ''}
        </Button>
      </div>
    </form>
  )
}
