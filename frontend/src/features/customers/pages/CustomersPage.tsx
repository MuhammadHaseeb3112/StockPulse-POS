import { AlarmClock, Plus, Search, Users } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import {
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Spinner,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from '@/components/ui'
import { cn } from '@/lib/cn'
import { formatMoney } from '@/lib/money'
import { useCustomers, useDue } from '../api'
import { CustomerForm } from '../components/CustomerForm'

function CustomerList() {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [owing, setOwing] = useState(false)
  const [page, setPage] = useState(1)
  const list = useCustomers({ search: search.trim() || undefined, has_balance: owing, page })
  const rows = list.data?.results ?? []
  const pages = list.data ? Math.max(1, Math.ceil(list.data.count / 50)) : 1
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-3">
        <Input
          className="min-w-56 flex-1"
          prefix={<Search className="size-4" aria-hidden />}
          placeholder="Name or mobile"
          aria-label="Search customers"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
        />
        <button
          type="button"
          aria-pressed={owing}
          onClick={() => {
            setOwing(!owing)
            setPage(1)
          }}
          className={cn(
            'h-11 rounded-xl border px-4 text-sm font-semibold',
            owing ? 'border-maroon bg-maroon-light text-maroon' : 'border-line bg-surface text-muted',
          )}
        >
          Has udhaar
        </button>
      </div>
      {list.isPending ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<Users className="size-8" />}
          title="No customers"
          description="Customers are added at billing or here."
        />
      ) : (
        <Card className="overflow-hidden">
          <ul className="divide-y divide-line">
            {rows.map((c) => (
              <li key={c.id}>
                <button
                  type="button"
                  onClick={() => navigate(`/customers/${c.id}`)}
                  className={cn(
                    'flex w-full items-center justify-between gap-3 px-4 py-3 text-left hover:bg-surface-2',
                    !c.is_active && 'opacity-60',
                  )}
                >
                  <span className="min-w-0">
                    <span className="block truncate font-semibold">{c.name}</span>
                    <span className="num text-sm text-muted">{c.phone}</span>
                  </span>
                  <span className="num text-right">
                    {Number(c.balance) > 0 ? (
                      <span className="block font-bold text-maroon dark:text-red-300">
                        {formatMoney(c.balance)}
                      </span>
                    ) : (
                      <span className="block text-sm text-muted">No udhaar</span>
                    )}
                    {c.credit_limit && (
                      <span className="text-xs text-muted">limit {formatMoney(c.credit_limit)}</span>
                    )}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Card>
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

function DueList() {
  const navigate = useNavigate()
  const [days, setDays] = useState(0)
  const due = useDue(days)
  const rows = due.data?.results ?? []
  const today = new Date().toLocaleDateString('en-CA')
  return (
    <div className="space-y-3">
      <div className="flex gap-2" role="radiogroup" aria-label="Show">
        {[
          { d: 0, label: 'Due today & late' },
          { d: 7, label: '+ next 7 days' },
        ].map((o) => (
          <button
            key={o.d}
            type="button"
            role="radio"
            aria-checked={days === o.d}
            onClick={() => setDays(o.d)}
            className={cn(
              'h-10 rounded-xl border px-4 text-sm font-semibold',
              days === o.d ? 'border-thread bg-thread/15 text-text' : 'border-line bg-surface text-muted',
            )}
          >
            {o.label}
          </button>
        ))}
      </div>
      {due.isPending ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<AlarmClock className="size-8" />}
          title="Nothing due"
          description="No udhaar is due."
        />
      ) : (
        <Card className="overflow-hidden">
          <ul className="divide-y divide-line">
            {rows.map((s) => {
              const late = s.due_date !== null && s.due_date < today
              return (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() => navigate(s.customer ? `/customers/${s.customer}` : `/sales/${s.id}`)}
                    className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left hover:bg-surface-2"
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-semibold">{s.customer_name}</span>
                      <span className="text-sm text-muted">
                        <span className="font-mono">{s.number}</span> ·{' '}
                        <span className="num">{s.customer_phone}</span>
                      </span>
                    </span>
                    <span className="text-right">
                      <span className="num block font-bold text-maroon dark:text-red-300">
                        {formatMoney(s.balance_due)}
                      </span>
                      <span
                        className={cn(
                          'text-xs',
                          late ? 'font-semibold text-maroon dark:text-red-300' : 'text-muted',
                        )}
                      >
                        {late ? 'Late · ' : 'Due '}
                        {s.due_date}
                      </span>
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        </Card>
      )}
    </div>
  )
}

export default function CustomersPage() {
  const navigate = useNavigate()
  const [adding, setAdding] = useState(false)
  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-accent-text">Customers and khata</p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Udhaar</h1>
        </div>
        <Button onClick={() => setAdding(true)}>
          <Plus className="size-4" aria-hidden /> Add customer
        </Button>
      </div>
      <Tabs defaultValue="customers">
        <TabsList>
          <TabsTrigger value="customers">Customers</TabsTrigger>
          <TabsTrigger value="due">Due</TabsTrigger>
        </TabsList>
        <TabsContent value="customers">
          <CustomerList />
        </TabsContent>
        <TabsContent value="due">
          <DueList />
        </TabsContent>
      </Tabs>
      <Modal open={adding} onOpenChange={setAdding} title="Add customer">
        {adding && <CustomerForm onDone={(c) => navigate(`/customers/${c.id}`)} />}
      </Modal>
    </div>
  )
}
