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

export type NavItem = {
  to: string
  label: string
  icon: LucideIcon
  /** Shown in the phone bottom bar (max 4 + "More"). */
  mobile?: boolean
  /** Roadmap phase where the screen is built (for placeholder pages). */
  phase: string
  devOnly?: boolean
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, mobile: true, phase: '1C' },
  { to: '/pos', label: 'Billing', icon: ScanBarcode, phase: '1B' },
  { to: '/sales', label: 'Sales', icon: ReceiptText, mobile: true, phase: '1B' },
  { to: '/customers', label: 'Udhaar', icon: Users, mobile: true, phase: '1B' },
  { to: '/products', label: 'Products', icon: Package, mobile: true, phase: '1A' },
  { to: '/stock', label: 'Stock', icon: Layers, phase: '1A' },
  { to: '/returns', label: 'Returns', icon: Undo2, phase: '1B' },
  { to: '/promotions', label: 'Promotions', icon: Tag, phase: '1C' },
  { to: '/reports', label: 'Reports', icon: BarChart3, phase: '1C' },
  { to: '/settings', label: 'Settings', icon: Settings, phase: '1A' },
  { to: '/ui-kit', label: 'UI kit', icon: Palette, phase: '0', devOnly: true },
]

export function visibleNavItems(): NavItem[] {
  return NAV_ITEMS.filter((item) => !item.devOnly || import.meta.env.DEV)
}
