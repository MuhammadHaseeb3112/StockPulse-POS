import { useState, type FormEvent } from 'react'
import { Button, Input, MoneyInput, Switch, Textarea, toast } from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { errorMessage, fieldError } from '@/lib/errors'
import type { Customer } from '@/lib/types'
import { useSaveCustomer } from '../api'

/** Add a customer (anyone) or edit one (manager/owner, incl. credit limit). */
export function CustomerForm({ customer, onDone }: { customer?: Customer; onDone: (c: Customer) => void }) {
  const me = useCurrentUser()
  const save = useSaveCustomer(customer?.id)
  const [name, setName] = useState(customer?.name ?? '')
  const [phone, setPhone] = useState(customer?.phone ?? '')
  const [address, setAddress] = useState(customer?.address ?? '')
  const [notes, setNotes] = useState(customer?.notes ?? '')
  const [limit, setLimit] = useState(customer?.credit_limit ?? '')
  const [active, setActive] = useState(customer?.is_active ?? true)
  const canLimit = me.permissions.is_manager

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(
      {
        name,
        phone,
        address,
        notes,
        ...(canLimit ? { credit_limit: limit === '' ? null : limit } : {}),
        ...(customer ? { is_active: active } : {}),
      },
      {
        onSuccess: (c) => {
          toast(customer ? 'Customer saved.' : 'Customer added.')
          onDone(c)
        },
      },
    )
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label="Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          error={fieldError(save.error, 'name')}
          autoFocus
        />
        <Input
          label="Mobile"
          inputMode="tel"
          placeholder="0300 1234567"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          error={fieldError(save.error, 'phone')}
        />
      </div>
      <Input label="Address (optional)" value={address} onChange={(e) => setAddress(e.target.value)} />
      <Textarea label="Notes (optional)" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />
      {canLimit && (
        <MoneyInput
          label="Udhaar limit (optional)"
          hint="Empty = no limit. Cashiers cannot go over it."
          value={limit}
          onValueChange={setLimit}
        />
      )}
      {customer && canLimit && <Switch label="Active" checked={active} onCheckedChange={setActive} />}
      {save.error && !fieldError(save.error, 'name') && !fieldError(save.error, 'phone') && (
        <p role="alert" className="text-sm font-semibold text-maroon">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex justify-end">
        <Button type="submit" loading={save.isPending}>
          {customer ? 'Save' : 'Add customer'}
        </Button>
      </div>
    </form>
  )
}
