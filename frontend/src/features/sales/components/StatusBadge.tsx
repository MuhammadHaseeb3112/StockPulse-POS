import { Badge } from '@/components/ui'
import { PAYMENT_STATUS_LABELS, type SaleListRow } from '@/lib/types'

export function SaleStatusBadge({ sale }: { sale: Pick<SaleListRow, 'status' | 'payment_status'> }) {
  if (sale.status === 'voided') return <Badge tone="unpaid">Voided</Badge>
  return <Badge tone={sale.payment_status}>{PAYMENT_STATUS_LABELS[sale.payment_status]}</Badge>
}
