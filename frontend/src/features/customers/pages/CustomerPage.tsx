import { ArrowLeft, MessageCircle, Pencil, Phone, Wallet } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import {
  Button,
  Card,
  EmptyState,
  Modal,
  Spinner,
  StatCard,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { SaleStatusBadge } from '@/features/sales/components/StatusBadge'
import { waLink } from '@/features/sales/whatsapp'
import { cn } from '@/lib/cn'
import { formatMoney } from '@/lib/money'
import { LEDGER_LABELS } from '@/lib/types'
import { useCustomer, useCustomerBills, useLedger } from '../api'
import { CustomerForm } from '../components/CustomerForm'
import { ReceivePaymentForm } from '../components/ReceivePaymentForm'

function when(value: string) {
  return new Date(value).toLocaleString('en-PK', { dateStyle: 'medium', timeStyle: 'short' })
}

function Bills({ id, open }: { id: number; open: boolean }) {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const bills = useCustomerBills(id, open, page)
  const rows = bills.data?.results ?? []
  const pages = bills.data ? Math.max(1, Math.ceil(bills.data.count / 50)) : 1
  if (bills.isPending) return <Spinner />
  if (!rows.length)
    return (
      <p className="py-6 text-center text-sm text-muted">{open ? 'No udhaar bills.' : 'No bills yet.'}</p>
    )
  return (
    <div className="space-y-3">
      <Card className="overflow-hidden">
        <ul className="divide-y divide-line">
          {rows.map((s) => (
            <li key={s.id}>
              <button
                type="button"
                onClick={() => navigate(`/sales/${s.id}`)}
                className="grid w-full grid-cols-[1fr_auto] items-center gap-3 px-4 py-3 text-left hover:bg-surface-2 sm:grid-cols-[9rem_1fr_auto_auto]"
              >
                <span className="font-mono text-sm font-semibold">{s.number}</span>
                <span className="text-sm text-muted">
                  {when(s.created_at)}
                  {s.due_date && Number(s.balance_due) > 0 ? ` · due ${s.due_date}` : ''}
                </span>
                <SaleStatusBadge sale={s} />
                <span className="num text-right">
                  <span className="block font-bold">{formatMoney(s.total)}</span>
                  {Number(s.balance_due) > 0 && (
                    <span className="text-xs font-semibold text-maroon dark:text-red-300">
                      left {formatMoney(s.balance_due)}
                    </span>
                  )}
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
    </div>
  )
}

function Khata({ id }: { id: number }) {
  const [page, setPage] = useState(1)
  const ledger = useLedger(id, page)
  const rows = ledger.data?.results ?? []
  const pages = ledger.data ? Math.max(1, Math.ceil(ledger.data.count / 50)) : 1
  if (ledger.isPending) return <Spinner />
  if (!rows.length) return <p className="py-6 text-center text-sm text-muted">Khata is empty.</p>
  return (
    <div className="space-y-3">
      <Card className="overflow-hidden">
        <ul className="divide-y divide-line">
          {rows.map((e) => {
            const plus = Number(e.amount) > 0
            return (
              <li
                key={e.id}
                className="grid grid-cols-[1fr_auto] gap-x-4 px-4 py-3 sm:grid-cols-[1fr_8rem_8rem]"
              >
                <div className="min-w-0">
                  <p className="font-semibold">
                    {LEDGER_LABELS[e.entry_type]}{' '}
                    <span className="font-mono text-sm font-normal text-muted">
                      {e.sale_number || e.payment_number}
                    </span>
                  </p>
                  <p className="text-xs text-muted">
                    {when(e.created_at)} · {e.user_name}
                    {e.note ? ` · ${e.note}` : ''}
                  </p>
                </div>
                <p
                  className={cn(
                    'num text-right font-bold',
                    plus ? 'text-maroon dark:text-red-300' : 'text-fern dark:text-emerald-300',
                  )}
                >
                  {plus ? '+' : '−'} {formatMoney(e.amount.replace('-', ''))}
                </p>
                <p className="num hidden text-right text-sm text-muted sm:block">
                  bal. {formatMoney(e.balance_after)}
                </p>
              </li>
            )
          })}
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
    </div>
  )
}

export default function CustomerPage() {
  const { id } = useParams()
  const customerId = Number(id)
  const me = useCurrentUser()
  const [params, setParams] = useSearchParams()
  const customer = useCustomer(customerId)
  const payFor = params.get('pay')
  const [dialog, setDialog] = useState<'edit' | 'pay' | null>(payFor ? 'pay' : null)

  if (customer.isPending) return <Spinner />
  if (!customer.data)
    return <EmptyState title="Customer not found" action={<Link to="/customers">Back</Link>} />
  const c = customer.data
  const owes = Number(c.balance) > 0
  const reminder = `Assalam o Alaikum ${c.name}, ${me.store.name} se yaad-dihani: aap ka udhaar ${formatMoney(c.balance)} baqi hai. Shukriya.`

  const close = () => {
    setDialog(null)
    if (payFor) setParams({}, { replace: true })
  }

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button asChild variant="ghost" size="icon" aria-label="Back to customers">
            <Link to="/customers">
              <ArrowLeft className="size-5" />
            </Link>
          </Button>
          <div>
            <p className="text-sm font-semibold text-accent-text">Udhaar</p>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">{c.name}</h1>
            <p className="num flex items-center gap-1 text-sm text-muted">
              <Phone className="size-3.5" aria-hidden /> {c.phone}
              {c.address ? ` · ${c.address}` : ''}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {owes && (
            <Button asChild variant="secondary">
              <a href={waLink(reminder, c.phone)} target="_blank" rel="noreferrer">
                <MessageCircle className="size-4" aria-hidden /> Remind
              </a>
            </Button>
          )}
          {me.permissions.is_manager && (
            <Button variant="secondary" onClick={() => setDialog('edit')}>
              <Pencil className="size-4" aria-hidden /> Edit
            </Button>
          )}
          <Button disabled={!owes} onClick={() => setDialog('pay')}>
            <Wallet className="size-4" aria-hidden /> Receive payment
          </Button>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <StatCard label="Udhaar now" value={formatMoney(c.balance)} />
        <StatCard label="Total bought" value={formatMoney(c.total_spent)} />
        <StatCard label="Udhaar limit" value={c.credit_limit ? formatMoney(c.credit_limit) : 'No limit'} />
      </div>
      {c.notes && <p className="rounded-xl bg-surface-2 px-4 py-3 text-sm">{c.notes}</p>}

      <Tabs defaultValue={owes ? 'open' : 'all'}>
        <TabsList>
          <TabsTrigger value="open">Udhaar bills</TabsTrigger>
          <TabsTrigger value="all">All bills</TabsTrigger>
          <TabsTrigger value="khata">Khata</TabsTrigger>
        </TabsList>
        <TabsContent value="open">
          <Bills id={c.id} open />
        </TabsContent>
        <TabsContent value="all">
          <Bills id={c.id} open={false} />
        </TabsContent>
        <TabsContent value="khata">
          <Khata id={c.id} />
        </TabsContent>
      </Tabs>

      <Modal open={dialog === 'edit'} onOpenChange={(o) => !o && close()} title="Edit customer">
        {dialog === 'edit' && <CustomerForm customer={c} onDone={close} />}
      </Modal>
      <Modal open={dialog === 'pay'} onOpenChange={(o) => !o && close()} title="Receive payment">
        {dialog === 'pay' && (
          <ReceivePaymentForm customer={c} saleId={payFor ? Number(payFor) : undefined} onDone={close} />
        )}
      </Modal>
    </div>
  )
}
