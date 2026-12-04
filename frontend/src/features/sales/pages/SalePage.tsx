import { ArrowLeft, Ban, Undo2, Wallet } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { Button, Card, EmptyState, Input, Modal, Spinner, toast } from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { errorMessage } from '@/lib/errors'
import { useSale, useVoidSale } from '../api'
import { BillActions } from '../components/BillActions'
import { BillDocument } from '../components/BillDocument'
import { SaleStatusBadge } from '../components/StatusBadge'

function VoidForm({ id, onClose }: { id: number; onClose: () => void }) {
  const voidSale = useVoidSale(id)
  const [reason, setReason] = useState('')
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault()
        voidSale.mutate(reason, {
          onSuccess: () => {
            toast('Bill voided. Stock is back.')
            onClose()
          },
        })
      }}
    >
      <p className="text-sm text-muted">
        Only for a bill made by mistake today. Stock comes back and any udhaar on it is cancelled. For a
        customer returning items, use Returns instead.
      </p>
      <Input
        label="Reason"
        placeholder="e.g. wrong item scanned"
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        autoFocus
      />
      {voidSale.error && <p className="text-sm font-semibold text-maroon">{errorMessage(voidSale.error)}</p>}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" variant="danger" loading={voidSale.isPending} disabled={!reason.trim()}>
          Void bill
        </Button>
      </div>
    </form>
  )
}

export default function SalePage() {
  const { id } = useParams()
  const me = useCurrentUser()
  const sale = useSale(id)
  const [voiding, setVoiding] = useState(false)

  if (sale.isPending) return <Spinner />
  if (!sale.data) return <EmptyState title="Bill not found" action={<Link to="/sales">Back to sales</Link>} />
  const s = sale.data
  const isToday = new Date(s.created_at).toDateString() === new Date().toDateString()

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button asChild variant="ghost" size="icon" aria-label="Back to sales">
            <Link to="/sales">
              <ArrowLeft className="size-5" />
            </Link>
          </Button>
          <div>
            <p className="text-sm font-semibold text-accent-text">Sales</p>
            <h1 className="flex items-center gap-3 text-2xl font-extrabold tracking-tight sm:text-3xl">
              {s.number} <SaleStatusBadge sale={s} />
            </h1>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {s.customer && Number(s.balance_due) > 0 && s.status === 'completed' && (
            <Button asChild variant="secondary">
              <Link to={`/customers/${s.customer}?pay=${s.id}`}>
                <Wallet className="size-4" aria-hidden /> Receive payment
              </Link>
            </Button>
          )}
          {s.status === 'completed' &&
            s.items.some((i) => Number(i.returned_quantity) < Number(i.quantity)) && (
              <Button asChild variant="secondary">
                <Link to={`/returns?sale=${s.id}`}>
                  <Undo2 className="size-4" aria-hidden /> Return items
                </Link>
              </Button>
            )}
          {me.permissions.is_manager && s.status === 'completed' && isToday && s.returns.length === 0 && (
            <Button variant="secondary" onClick={() => setVoiding(true)}>
              <Ban className="size-4" aria-hidden /> Void
            </Button>
          )}
        </div>
      </div>

      <BillActions sale={s} store={me.store} />

      <Card className="p-4 sm:p-8">
        <BillDocument sale={s} store={me.store} />
      </Card>

      <Modal open={voiding} onOpenChange={setVoiding} title={`Void ${s.number}`}>
        {voiding && <VoidForm id={s.id} onClose={() => setVoiding(false)} />}
      </Modal>
    </div>
  )
}
