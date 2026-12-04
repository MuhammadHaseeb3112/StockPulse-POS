import { ReceiptText, ScanBarcode, Search } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Button, Card, EmptyState, Input, Select, Spinner } from '@/components/ui'
import { formatMoney } from '@/lib/money'
import { useSales, type SaleFilters } from '../api'
import { SaleStatusBadge } from '../components/StatusBadge'

function today() {
  return new Date().toLocaleDateString('en-CA')
}

export default function SalesPage() {
  const navigate = useNavigate()
  const [filters, setFilters] = useState<SaleFilters>({ date: today(), page: 1 })
  const sales = useSales({ ...filters, q: filters.q?.trim() || undefined })
  const rows = sales.data?.results ?? []
  const pages = sales.data ? Math.max(1, Math.ceil(sales.data.count / 50)) : 1
  const set = (patch: Partial<SaleFilters>) => setFilters((f) => ({ ...f, ...patch, page: patch.page ?? 1 }))

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Sales</h1>
        <Button asChild>
          <Link to="/pos">
            <ScanBarcode className="size-4" aria-hidden /> New bill
          </Link>
        </Button>
      </div>

      <div className="flex flex-wrap gap-3">
        <Input
          className="min-w-56 flex-1"
          prefix={<Search className="size-4" aria-hidden />}
          placeholder="Bill no., customer name or mobile"
          aria-label="Search bills"
          value={filters.q ?? ''}
          onChange={(e) => set({ q: e.target.value, date: e.target.value ? undefined : filters.date })}
        />
        <Input
          type="date"
          aria-label="Date"
          className="w-44"
          value={filters.date ?? ''}
          onChange={(e) => set({ date: e.target.value || undefined })}
        />
        <Select
          aria-label="Payment"
          className="w-40"
          value={filters.payment_status ?? ''}
          onChange={(e) => set({ payment_status: e.target.value || undefined })}
          options={[
            { value: '', label: 'All payments' },
            { value: 'paid', label: 'Paid' },
            { value: 'partial', label: 'Part paid' },
            { value: 'unpaid', label: 'Unpaid' },
          ]}
        />
        <Select
          aria-label="Status"
          className="w-40"
          value={filters.status ?? ''}
          onChange={(e) => set({ status: e.target.value || undefined })}
          options={[
            { value: '', label: 'All bills' },
            { value: 'completed', label: 'Completed' },
            { value: 'voided', label: 'Voided' },
          ]}
        />
      </div>

      {sales.isPending ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<ReceiptText className="size-8" />}
          title="No bills"
          description="Try another date or search."
        />
      ) : (
        <Card className="overflow-hidden">
          <ul className="divide-y divide-line">
            {rows.map((sale) => (
              <li key={sale.id}>
                <button
                  type="button"
                  onClick={() => navigate(`/sales/${sale.id}`)}
                  className="grid w-full grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 px-4 py-3 text-left hover:bg-surface-2 sm:grid-cols-[9rem_1fr_auto_auto]"
                >
                  <span className="font-mono text-sm font-semibold">{sale.number}</span>
                  <span className="min-w-0 text-sm text-muted sm:order-none">
                    <span className="block truncate text-text">{sale.customer_name || 'Walk-in'}</span>
                    {new Date(sale.created_at).toLocaleString('en-PK', {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    })}{' '}
                    · {sale.cashier_name}
                  </span>
                  <SaleStatusBadge sale={sale} />
                  <span className="num text-right">
                    <span className="block font-bold">{formatMoney(sale.total)}</span>
                    {Number(sale.balance_due) > 0 && (
                      <span className="text-xs font-semibold text-maroon dark:text-red-300">
                        due {formatMoney(sale.balance_due)}
                      </span>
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
          <Button
            variant="secondary"
            disabled={(filters.page ?? 1) <= 1}
            onClick={() => set({ page: (filters.page ?? 1) - 1 })}
          >
            Previous
          </Button>
          <span className="text-sm text-muted">
            Page {filters.page ?? 1} of {pages}
          </span>
          <Button
            variant="secondary"
            disabled={(filters.page ?? 1) >= pages}
            onClick={() => set({ page: (filters.page ?? 1) + 1 })}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  )
}
