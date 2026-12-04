import { Copy, KeyRound, Pencil, Search, UserPlus, Users } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import {
  Badge,
  Button,
  ChipGroup,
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
import { ROLE_LABELS, type StaffUser } from '@/lib/types'
import { useCreateStaff, useResetPassword, useStaff, useUpdateStaff, type StaffInput } from '../api'

type FormState = {
  username: string
  first_name: string
  last_name: string
  phone: string
  role: 'manager' | 'cashier'
  branches: number[]
  default_branch: number | null
  is_active: boolean
}

function TemporaryPassword({ username, password }: { username: string; password: string }) {
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(password)
      toast('Password copied.')
    } catch {
      toast('Could not copy. Please write it down.', 'error')
    }
  }
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">
        Give these details to the user.{' '}
        <strong className="text-text">The password is shown only once.</strong> They must change it when they
        log in.
      </p>
      <div className="stitch-border space-y-3 rounded-2xl bg-surface-2 p-4">
        <div>
          <p className="text-xs font-bold tracking-wide text-muted uppercase">Username</p>
          <p className="font-mono text-lg font-bold">{username}</p>
        </div>
        <div>
          <p className="text-xs font-bold tracking-wide text-muted uppercase">Temporary password</p>
          <p className="font-mono text-2xl font-extrabold tracking-wider">{password}</p>
        </div>
      </div>
      <Button variant="secondary" className="w-full" onClick={() => void copy()}>
        <Copy className="size-4" aria-hidden /> Copy password
      </Button>
    </div>
  )
}

function StaffForm({
  user,
  onClose,
  onCreated,
}: {
  user: StaffUser | null
  onClose: () => void
  onCreated: (username: string, password: string) => void
}) {
  const me = useCurrentUser()
  const isOwner = me.permissions.is_owner
  const isSelf = user?.id === me.id
  const create = useCreateStaff()
  const update = useUpdateStaff()
  const mutation = user ? update : create

  const [form, setForm] = useState<FormState>(() => ({
    username: user?.username ?? '',
    first_name: user?.first_name ?? '',
    last_name: user?.last_name ?? '',
    phone: user?.phone ?? '',
    role: user?.role === 'manager' ? 'manager' : 'cashier',
    branches: user?.branches ?? (me.branches.length === 1 ? [me.branches[0].id] : []),
    default_branch: user?.default_branch ?? null,
    is_active: user?.is_active ?? true,
  }))
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm({ ...form, [key]: value })

  const branchOptions = me.branches.map((b) => ({ value: b.id, label: b.name }))
  const defaultOptions = form.branches.map((id) => ({
    value: String(id),
    label: me.branches.find((b) => b.id === id)?.name ?? `Branch ${id}`,
  }))

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    const base: StaffInput = { first_name: form.first_name, last_name: form.last_name, phone: form.phone }
    if (!isSelf) {
      base.branches = form.branches
      base.default_branch =
        form.default_branch && form.branches.includes(form.default_branch) ? form.default_branch : null
    }
    if (user) {
      const data: StaffInput & { id: number } = { id: user.id, ...base }
      if (!isSelf) data.is_active = form.is_active
      if (isOwner && !isSelf) data.role = form.role
      if (data.default_branch === null) delete data.default_branch
      update.mutate(data, {
        onSuccess: () => {
          toast('Saved.')
          onClose()
        },
      })
    } else {
      create.mutate(
        { ...base, username: form.username.trim(), role: form.role },
        { onSuccess: (result) => onCreated(result.user.username, result.temporary_password) },
      )
    }
  }

  const err = (f: string) => fieldError(mutation.error, f)
  const knownFields = ['username', 'branches', 'default_branch', 'role', 'first_name', 'phone']
  const general = mutation.error && !knownFields.some((f) => err(f)) ? errorMessage(mutation.error) : null

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {!user && (
        <Input
          label="Username"
          autoComplete="off"
          autoCapitalize="none"
          value={form.username}
          onChange={(e) => set('username', e.target.value.replace(/\s/g, ''))}
          error={err('username')}
          hint="They log in with this. Tip: add the shop name, e.g. faran.ali"
          autoFocus
        />
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label="First name"
          value={form.first_name}
          onChange={(e) => set('first_name', e.target.value)}
        />
        <Input label="Last name" value={form.last_name} onChange={(e) => set('last_name', e.target.value)} />
      </div>
      <Input
        label="Mobile"
        inputMode="tel"
        value={form.phone}
        onChange={(e) => set('phone', e.target.value)}
      />

      {!isSelf && (
        <>
          {isOwner ? (
            <Select
              label="Role"
              value={form.role}
              onChange={(e) => set('role', e.target.value as FormState['role'])}
              error={err('role')}
              options={[
                { value: 'cashier', label: 'Cashier — billing, returns, udhaar' },
                { value: 'manager', label: 'Manager — also products, stock, staff' },
              ]}
            />
          ) : (
            <p className="text-sm text-muted">Role: Cashier (managers can add cashiers only)</p>
          )}
          <ChipGroup
            label="Branches"
            options={branchOptions}
            value={form.branches}
            onChange={(v) => set('branches', v)}
            error={err('branches')}
          />
          {form.branches.length > 1 && (
            <Select
              label="Opens in branch"
              value={String(form.default_branch ?? form.branches[0])}
              onChange={(e) => set('default_branch', Number(e.target.value))}
              options={defaultOptions}
              error={err('default_branch')}
            />
          )}
          {user && (
            <Switch
              label="Account is active"
              description="Turn off when someone leaves. They are logged out at once."
              checked={form.is_active}
              onCheckedChange={(v) => set('is_active', v)}
            />
          )}
        </>
      )}

      {general && (
        <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
          {general}
        </p>
      )}
      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" loading={mutation.isPending}>
          {user ? 'Save' : 'Add and get password'}
        </Button>
      </div>
    </form>
  )
}

export default function StaffPage() {
  const me = useCurrentUser()
  const [role, setRole] = useState('')
  const [search, setSearch] = useState('')
  const staff = useStaff({ role: role || undefined, search: search.trim() || undefined })
  const reset = useResetPassword()
  const [editing, setEditing] = useState<StaffUser | null | 'new'>(null)
  const [password, setPassword] = useState<{ username: string; password: string } | null>(null)
  const [confirmReset, setConfirmReset] = useState<StaffUser | null>(null)

  const branchName = (id: number) => me.branches.find((b) => b.id === id)?.code ?? `#${id}`

  const doReset = (user: StaffUser) => {
    reset.mutate(user.id, {
      onSuccess: (result) => {
        setConfirmReset(null)
        setPassword({ username: user.username, password: result.temporary_password })
      },
      onError: (err) => toast(errorMessage(err), 'error'),
    })
  }

  const rows = staff.data?.results ?? []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <Input
          className="min-w-48 flex-1"
          placeholder="Search name, username, mobile"
          prefix={<Search className="size-4" aria-hidden />}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Search staff"
        />
        {me.permissions.is_owner && (
          <Select
            aria-label="Role"
            value={role}
            onChange={(e) => setRole(e.target.value)}
            options={[
              { value: '', label: 'All roles' },
              { value: 'manager', label: 'Managers' },
              { value: 'cashier', label: 'Cashiers' },
            ]}
          />
        )}
        <Button onClick={() => setEditing('new')}>
          <UserPlus className="size-4" aria-hidden /> Add staff
        </Button>
      </div>

      {staff.isPending ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<Users className="size-8" />}
          title="No staff found"
          description="Add your managers and cashiers."
        />
      ) : (
        <Table>
          <THead>
            <tr>
              <TH>Name</TH>
              <TH>Role</TH>
              <TH className="hidden md:table-cell">Branches</TH>
              <TH>Status</TH>
              <TH className="w-24">
                <span className="sr-only">Actions</span>
              </TH>
            </tr>
          </THead>
          <TBody>
            {rows.map((user) => {
              const isSelf = user.id === me.id
              const editable = user.role !== 'owner' || isSelf
              return (
                <TR key={user.id}>
                  <TD>
                    <p className="font-semibold">
                      {user.full_name}
                      {isSelf && <span className="ml-1 text-xs text-muted">(you)</span>}
                    </p>
                    <p className="font-mono text-xs text-muted">{user.username}</p>
                  </TD>
                  <TD>{ROLE_LABELS[user.role]}</TD>
                  <TD className="hidden text-muted md:table-cell">
                    {user.role === 'owner' ? 'All' : user.branches.map(branchName).join(', ')}
                  </TD>
                  <TD>
                    {!user.is_active ? (
                      <Badge tone="voided">Off</Badge>
                    ) : user.must_change_password ? (
                      <Badge tone="partial">New password</Badge>
                    ) : (
                      <Badge tone="paid">Active</Badge>
                    )}
                  </TD>
                  <TD>
                    <div className="flex justify-end gap-1">
                      {!isSelf && user.role !== 'owner' && (
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Reset password of ${user.username}`}
                          title="Reset password"
                          onClick={() => setConfirmReset(user)}
                        >
                          <KeyRound className="size-4" />
                        </Button>
                      )}
                      {editable && (
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Edit ${user.username}`}
                          onClick={() => setEditing(user)}
                        >
                          <Pencil className="size-4" />
                        </Button>
                      )}
                    </div>
                  </TD>
                </TR>
              )
            })}
          </TBody>
        </Table>
      )}

      <Modal
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing === 'new' ? 'Add staff' : 'Edit staff'}
      >
        {editing !== null && (
          <StaffForm
            user={editing === 'new' ? null : editing}
            onClose={() => setEditing(null)}
            onCreated={(username, pwd) => {
              setEditing(null)
              setPassword({ username, password: pwd })
            }}
          />
        )}
      </Modal>

      <Modal
        open={confirmReset !== null}
        onOpenChange={(open) => !open && setConfirmReset(null)}
        title="Reset password?"
        description={
          confirmReset ? `${confirmReset.full_name} will be logged out and get a new temporary password.` : ''
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmReset(null)}>
              Cancel
            </Button>
            <Button loading={reset.isPending} onClick={() => confirmReset && doReset(confirmReset)}>
              Reset password
            </Button>
          </>
        }
      >
        <p className="text-sm text-muted">Use this when a staff member forgets their password.</p>
      </Modal>

      <Modal
        open={password !== null}
        onOpenChange={(open) => !open && setPassword(null)}
        title="Login details"
      >
        {password && <TemporaryPassword username={password.username} password={password.password} />}
      </Modal>
    </div>
  )
}
