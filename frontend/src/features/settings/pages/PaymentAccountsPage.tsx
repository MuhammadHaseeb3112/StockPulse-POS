import { Landmark, Pencil, Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import {
  Badge,
  Button,
  EmptyState,
  Input,
  Modal,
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
} from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { errorMessage, fieldError } from '@/lib/errors'
import { ACCOUNT_TYPE_LABELS, type PaymentAccount, type PaymentAccountType } from '@/lib/types'
import { usePaymentAccounts, useSaveAccount, type AccountInput } from '../api'
import { OwnerOnlyNote } from '../components/SettingsLayout'

const EMPTY: AccountInput = { name: '', account_type: 'bank', account_number: '', is_active: true }
const TYPE_OPTIONS = (Object.keys(ACCOUNT_TYPE_LABELS) as PaymentAccountType[]).map((value) => ({
  value,
  label: ACCOUNT_TYPE_LABELS[value],
}))

function AccountForm({ account, onClose }: { account: PaymentAccount | null; onClose: () => void }) {
  const [form, setForm] = useState<AccountInput>(account ?? EMPTY)
  const save = useSaveAccount()
  const set = <K extends keyof AccountInput>(key: K, value: AccountInput[K]) =>
    setForm({ ...form, [key]: value })

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate(
      { id: account?.id, ...form },
      {
        onSuccess: () => {
          toast(account ? 'Account saved.' : 'Account added.')
          onClose()
        },
      },
    )
  }
  const err = (f: string) => fieldError(save.error, f)

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <Input
        label="Name"
        placeholder="e.g. Meezan – Owner, JazzCash 0300…"
        value={form.name}
        onChange={(e) => set('name', e.target.value)}
        error={err('name')}
        autoFocus
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label="Type"
          value={form.account_type}
          onChange={(e) => set('account_type', e.target.value as PaymentAccountType)}
          options={TYPE_OPTIONS}
        />
        <Input
          label="Account / mobile number"
          value={form.account_number}
          onChange={(e) => set('account_number', e.target.value)}
          hint="Shown to customers in udhaar reminders."
        />
      </div>
      {account && (
        <Switch label="In use" checked={form.is_active} onCheckedChange={(v) => set('is_active', v)} />
      )}
      {save.error && !err('name') && (
        <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" loading={save.isPending}>
          {account ? 'Save' : 'Add account'}
        </Button>
      </div>
    </form>
  )
}

export default function PaymentAccountsPage() {
  const me = useCurrentUser()
  const canEdit = me.permissions.can_edit_store
  const accounts = usePaymentAccounts()
  const [editing, setEditing] = useState<PaymentAccount | null | 'new'>(null)

  if (accounts.isPending) return <Spinner />
  const rows = accounts.data ?? []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-xl text-sm text-muted">
          Where non-cash money goes. At billing the cashier picks the account for bank, JazzCash, EasyPaisa or
          card payments.
        </p>
        {canEdit && (
          <Button onClick={() => setEditing('new')}>
            <Plus className="size-4" aria-hidden /> Add account
          </Button>
        )}
      </div>
      {!canEdit && <OwnerOnlyNote />}

      {rows.length === 0 ? (
        <EmptyState
          icon={<Landmark className="size-8" />}
          title="No accounts yet"
          description="Add your bank, JazzCash or EasyPaisa accounts so payments can be recorded against them."
          action={
            canEdit && (
              <Button onClick={() => setEditing('new')}>
                <Plus className="size-4" aria-hidden /> Add account
              </Button>
            )
          }
        />
      ) : (
        <Table>
          <THead>
            <tr>
              <TH>Name</TH>
              <TH>Type</TH>
              <TH className="hidden sm:table-cell">Number</TH>
              <TH>Status</TH>
              {canEdit && (
                <TH className="w-12">
                  <span className="sr-only">Actions</span>
                </TH>
              )}
            </tr>
          </THead>
          <TBody>
            {rows.map((account) => (
              <TR key={account.id}>
                <TD className="font-semibold">{account.name}</TD>
                <TD>{ACCOUNT_TYPE_LABELS[account.account_type]}</TD>
                <TD className="hidden font-mono text-xs text-muted sm:table-cell">
                  {account.account_number || '—'}
                </TD>
                <TD>{account.is_active ? <Badge tone="paid">In use</Badge> : <Badge>Off</Badge>}</TD>
                {canEdit && (
                  <TD>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Edit ${account.name}`}
                      onClick={() => setEditing(account)}
                    >
                      <Pencil className="size-4" />
                    </Button>
                  </TD>
                )}
              </TR>
            ))}
          </TBody>
        </Table>
      )}

      <Modal
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing === 'new' ? 'Add payment account' : 'Edit payment account'}
      >
        {editing !== null && (
          <AccountForm account={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />
        )}
      </Modal>
    </div>
  )
}
