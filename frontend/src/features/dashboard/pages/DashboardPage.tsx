import { ScanBarcode } from 'lucide-react'
import { Link } from 'react-router'
import { FabricRollIcon } from '@/components/icons/ClothingIcons'
import { Button, EmptyState } from '@/components/ui'

/** Owner dashboard. Real cards and charts arrive in Phase 1C. */
export default function DashboardPage() {
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <p className="text-sm font-semibold text-accent-text">Dashboard</p>
        <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Your store at a glance</h1>
      </div>
      <div className="tape-divider" />
      <EmptyState
        icon={<FabricRollIcon size={34} />}
        title="Setup is ready"
        description="Sales, udhaar and stock cards will show here once products and billing are added (Phase 1)."
        action={
          <Button asChild variant="accent">
            <Link to="/pos">
              <ScanBarcode className="size-5" aria-hidden /> Open billing
            </Link>
          </Button>
        }
      />
    </div>
  )
}
