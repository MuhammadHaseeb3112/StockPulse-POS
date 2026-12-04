import { Building2, Pencil, Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import {
  Badge,
  Button,
  EmptyState,
  Input,
  Modal,
  Spinner,
  Switch,
  Table,
  TBody,
  TD,
  TH,
  THead,
  TR,
  Textarea,
  toast,
} from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { errorMessage, fieldError } from '@/lib/errors'
import type { Branch } from '@/lib/types'
import { useBranches, useSaveBranch, type BranchInput } from '../api'
import { OwnerOnlyNote } from '../components/SettingsLayout'

const EMPTY: BranchInput = { name: '', code: '', phone: '', address: '', is_active: true }

function BranchForm({ branch, onClose }: { branch: Branch | null; onClose: () => void }) {
  const [form, setForm] = useState<BranchInput>(branch ?? EMPTY)
  const save = useSaveBranch()
  const set = <K extends keyof BranchInput>(key: K, value: BranchInput[K]) =>
    setForm({ ...form, [key]: value })

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate(
      { id: branch?.id, ...form },
      {
        onSuccess: () => {
          toast(branch ? 'Branch saved.' : 'Branch added.')
          onClose()
        },
      },
    )
  }
  const err = (f: string) => fieldError(save.error, f)
  const general =
    save.error && !err('name') && !err('code') && !err('is_active') ? errorMessage(save.error) : null

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-[1fr_9rem]">
        <Input
          label="Branch name"
          value={form.name}
          onChange={(e) => set('name', e.target.value)}
          error={err('name')}
          autoFocus
        />
        <Input
          label="Code"
          value={form.code}
          onChange={(e) => set('code', e.target.value.toUpperCase())}
          error={err('code')}
          hint="Used in bill numbers"
          maxLength={10}
        />
      </div>
      <Input
        label="Phone"
        inputMode="tel"
        value={form.phone}
        onChange={(e) => set('phone', e.target.value)}
      />
      <Textarea
        label="Address"
        rows={2}
        value={form.address}
        onChange={(e) => set('address', e.target.value)}
      />
      {branch && (
        <Switch
          label="Branch is open"
          description="A closed branch cannot be used for billing."
          checked={form.is_active}
          onCheckedChange={(v) => set('is_active', v)}
        />
      )}
      {(general || err('is_active')) && (
        <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
          {general ?? err('is_active')}
        </p>
      )}
      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" loading={save.isPending}>
          {branch ? 'Save' : 'Add branch'}
        </Button>
      </div>
    </form>
  )
}

export default function BranchesPage() {
  const me = useCurrentUser()
  const canEdit = me.permissions.can_edit_store
  const branches = useBranches()
  const [editing, setEditing] = useState<Branch | null | 'new'>(null)

  if (branches.isPending) return <Spinner />
  const rows = branches.data ?? []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">Every bill and stock count belongs to a branch.</p>
        {canEdit && (
          <Button onClick={() => setEditing('new')}>
            <Plus className="size-4" aria-hidden /> Add branch
          </Button>
        )}
      </div>
      {!canEdit && <OwnerOnlyNote />}

      {rows.length === 0 ? (
        <EmptyState icon={<Building2 className="size-8" />} title="No branches" />
      ) : (
        <Table>
          <THead>
            <tr>
              <TH>Branch</TH>
              <TH>Code</TH>
              <TH className="hidden sm:table-cell">Phone</TH>
              <TH>Status</TH>
              {canEdit && (
                <TH className="w-12">
                  <span className="sr-only">Actions</span>
                </TH>
              )}
            </tr>
          </THead>
          <TBody>
            {rows.map((branch) => (
              <TR key={branch.id}>
                <TD className="font-semibold">{branch.name}</TD>
                <TD className="font-mono text-xs">{branch.code}</TD>
                <TD className="hidden text-muted sm:table-cell">{branch.phone || '—'}</TD>
                <TD>{branch.is_active ? <Badge tone="paid">Open</Badge> : <Badge>Closed</Badge>}</TD>
                {canEdit && (
                  <TD>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Edit ${branch.name}`}
                      onClick={() => setEditing(branch)}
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
        title={editing === 'new' ? 'Add branch' : 'Edit branch'}
      >
        {editing !== null && (
          <BranchForm branch={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />
        )}
      </Modal>
    </div>
  )
}
