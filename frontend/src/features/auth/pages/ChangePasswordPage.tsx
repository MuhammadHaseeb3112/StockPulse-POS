import { Navigate, useNavigate } from 'react-router'
import { Button, Card, Spinner, toast } from '@/components/ui'
import { logout } from '@/lib/api'
import { AuthLayout, authCardClass } from '../components/AuthLayout'
import { PasswordForm } from '../components/PasswordForm'
import { useMe } from '../useMe'

/** First login: the temporary password must be replaced before anything else. */
export function FirstPasswordPage() {
  const navigate = useNavigate()
  const me = useMe()

  if (me.isPending) {
    return (
      <div className="grid min-h-dvh place-items-center">
        <Spinner />
      </div>
    )
  }

  if (me.data && !me.data.must_change_password) return <Navigate to="/" replace />

  const name = me.data?.first_name || me.data?.username

  return (
    <AuthLayout>
      <div className={authCardClass}>
        <h1 className="text-2xl font-extrabold tracking-tight">Set your own password</h1>
        <p className="mt-1 text-sm text-muted">
          {name ? `Welcome, ${name}. ` : ''}You logged in with a temporary password. Choose a new one to
          continue.
        </p>
        <div className="tape-divider my-5" />
        <PasswordForm
          submitLabel="Save and continue"
          onDone={() => {
            toast('Password saved. Welcome to StockPulse!')
            navigate('/', { replace: true })
          }}
        />
        <Button
          variant="ghost"
          className="mt-3 w-full"
          onClick={() => void logout().then(() => navigate('/login', { replace: true }))}
        >
          Log out
        </Button>
      </div>
    </AuthLayout>
  )
}

/** Change password from the user menu (inside the app). */
export default function ChangePasswordPage() {
  const navigate = useNavigate()
  return (
    <div className="mx-auto max-w-md space-y-6">
      <div>
        <p className="text-sm font-semibold text-accent-text">Account</p>
        <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Change password</h1>
        <p className="mt-1 text-sm text-muted">
          You will stay logged in here; other devices will be logged out.
        </p>
      </div>
      <Card className="p-5 sm:p-6">
        <PasswordForm
          onDone={() => {
            toast('Password changed.')
            navigate('/', { replace: true })
          }}
        />
      </Card>
    </div>
  )
}
