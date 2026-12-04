import {
  BarChart3,
  LayoutDashboard,
  Layers,
  type LucideIcon,
  Package,
  Palette,
  ReceiptText,
  ScanBarcode,
  Settings,
  Tag,
  Undo2,
  Users,
} from 'lucide-react'
import { roleAtLeast, type Role } from '@/lib/types'

export type NavItem = {
  to: string
  label: string
  icon: LucideIcon
  /** Shown in the phone bottom bar (max 4 + "More"). */
  mobile?: boolean
  /** Roadmap phase where the screen is built (for placeholder pages). */
  phase: string
  /** Lowest role that sees this item (docs/BUSINESS_RULES.md roles table). */
  minRole: Role
  devOnly?: boolean
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, mobile: true, phase: '1C', minRole: 'cashier' },
  { to: '/pos', label: 'Billing', icon: ScanBarcode, phase: '1B', minRole: 'cashier' },
  { to: '/sales', label: 'Sales', icon: ReceiptText, mobile: true, phase: '1B', minRole: 'cashier' },
  { to: '/customers', label: 'Udhaar', icon: Users, mobile: true, phase: '1B', minRole: 'cashier' },
  { to: '/returns', label: 'Returns', icon: Undo2, phase: '1B', minRole: 'cashier' },
  { to: '/products', label: 'Products', icon: Package, mobile: true, phase: '1A', minRole: 'manager' },
  { to: '/stock', label: 'Stock', icon: Layers, phase: '1A', minRole: 'manager' },
  { to: '/promotions', label: 'Promotions', icon: Tag, phase: '1C', minRole: 'manager' },
  { to: '/reports', label: 'Reports', icon: BarChart3, phase: '1C', minRole: 'manager' },
  { to: '/settings', label: 'Settings', icon: Settings, phase: '1A', minRole: 'manager' },
  { to: '/ui-kit', label: 'UI kit', icon: Palette, phase: '0', minRole: 'cashier', devOnly: true },
]

export function visibleNavItems(role: Role | undefined): NavItem[] {
  return NAV_ITEMS.filter((item) => roleAtLeast(role, item.minRole) && (!item.devOnly || import.meta.env.DEV))
}

/** Phone bottom bar: the first 4 mobile items the role can see. */
export function mobileNavItems(role: Role | undefined): { main: NavItem[]; rest: NavItem[] } {
  const items = visibleNavItems(role)
  const main = items.filter((item) => item.mobile).slice(0, 4)
  const rest = items.filter((item) => !main.includes(item))
  return { main, rest }
}
