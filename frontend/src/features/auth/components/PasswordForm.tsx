import { useQueryClient } from '@tanstack/react-query'
import { KeyRound } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button, Input } from '@/components/ui'
import { changePassword } from '@/lib/api'
import { errorMessage, fieldError } from '@/lib/errors'
import { PasswordToggle } from './PasswordToggle'
import { passwordProblems } from '../password'
import { ME_KEY } from '../useMe'

export function PasswordForm({
  onDone,
  submitLabel = 'Save new password',
}: {
  onDone: () => void
  submitLabel?: string
}) {
  const client = useQueryClient()
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [show, setShow] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [localError, setLocalError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const problems = passwordProblems(newPassword)

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    setLocalError(null)
    if (!oldPassword || !newPassword) return setLocalError('Fill in all fields.')
    if (problems.length) return setLocalError(problems.join(' · '))
    if (newPassword !== confirm) return setLocalError('The two new passwords do not match.')
    setLoading(true)
    try {
      await changePassword(oldPassword, newPassword)
      await client.invalidateQueries({ queryKey: ME_KEY })
      onDone()
    } catch (err) {
      setError(err)
    } finally {
      setLoading(false)
    }
  }

  const type = show ? 'text' : 'password'
  const generalError =
    localError ??
    (error && !fieldError(error, 'old_password') && !fieldError(error, 'new_password')
      ? errorMessage(error)
      : null)

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <Input
        label="Current password"
        type={type}
        autoComplete="current-password"
        value={oldPassword}
        onChange={(e) => setOldPassword(e.target.value)}
        error={fieldError(error, 'old_password')}
        suffix={<PasswordToggle shown={show} onToggle={() => setShow((v) => !v)} />}
      />
      <Input
        label="New password"
        type={type}
        autoComplete="new-password"
        value={newPassword}
        onChange={(e) => setNewPassword(e.target.value)}
        error={fieldError(error, 'new_password')}
        hint={
          newPassword
            ? problems.length
              ? problems.join(' · ')
              : 'Looks good'
            : 'At least 8 characters, not only numbers.'
        }
      />
      <Input
        label="Type new password again"
        type={type}
        autoComplete="new-password"
        value={confirm}
        onChange={(e) => setConfirm(e.target.value)}
      />
      {generalError && (
        <p role="alert" className="rounded-xl bg-maroon-light px-3 py-2 text-sm font-semibold text-maroon">
          {generalError}
        </p>
      )}
      <Button type="submit" size="lg" className="w-full" loading={loading}>
        {!loading && <KeyRound className="size-5" aria-hidden />}
        {submitLabel}
      </Button>
    </form>
  )
}
