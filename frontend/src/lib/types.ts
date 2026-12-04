/** Shapes returned by the StockPulse API (docs/API.md). Money and percents are strings. */

export type Role = 'owner' | 'manager' | 'cashier'

export type BranchMini = { id: number; name: string; code: string }

export type Branch = BranchMini & {
  phone: string
  address: string
  is_active: boolean
}

export type LabelMode = 'a4_sheet' | 'label_printer'

export type Store = {
  id: number
  name: string
  phone: string
  address: string
  ntn: string
  currency: 'PKR'
  tax_rate: string
  prices_include_tax: boolean
  cashier_max_discount_percent: string
  managers_can_see_cost: boolean
  cashiers_can_give_credit: boolean
  allow_manual_discount_on_promo: boolean
  allow_negative_stock: boolean
  return_days_limit: number
  receipt_header: string
  receipt_footer: string
  label_mode: LabelMode
  label_show_sku: boolean
}

export type MePermissions = {
  is_owner: boolean
  is_manager: boolean
  can_see_cost: boolean
  can_give_credit: boolean
  can_manage_staff: boolean
  can_edit_store: boolean
}

export type Me = {
  id: number
  username: string
  first_name: string
  last_name: string
  full_name: string
  email: string
  phone: string
  role: Role
  must_change_password: boolean
  default_branch: number | null
  store: Store
  branches: BranchMini[]
  permissions: MePermissions
}

export type PaymentAccountType = 'cash' | 'bank' | 'jazzcash' | 'easypaisa' | 'card'

export type PaymentAccount = {
  id: number
  name: string
  account_type: PaymentAccountType
  account_number: string
  is_active: boolean
}

export type StaffUser = {
  id: number
  username: string
  first_name: string
  last_name: string
  full_name: string
  phone: string
  role: Role
  is_active: boolean
  must_change_password: boolean
  branches: number[]
  default_branch: number | null
  last_login: string | null
  date_joined: string
}

export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] }

export const ROLE_LABELS: Record<Role, string> = { owner: 'Owner', manager: 'Manager', cashier: 'Cashier' }

export const ACCOUNT_TYPE_LABELS: Record<PaymentAccountType, string> = {
  cash: 'Cash',
  bank: 'Bank',
  jazzcash: 'JazzCash',
  easypaisa: 'EasyPaisa',
  card: 'Card machine',
}

const RANK: Record<Role, number> = { cashier: 1, manager: 2, owner: 3 }

/** Role ladder: owner ⊃ manager ⊃ cashier. */
export function roleAtLeast(role: Role | undefined, minimum: Role): boolean {
  return role ? RANK[role] >= RANK[minimum] : false
}

// ------------------------------------------------------------------ catalog

export type Unit = {
  id: number
  name: string
  short_name: string
  allow_decimal: boolean
  is_active: boolean
}
export type SizeSet = { id: number; name: string; values: string[]; is_active: boolean }
export type Color = { id: number; name: string }
export type Category = {
  id: number
  name: string
  parent: number | null
  default_unit: number | null
  default_size_set: number | null
  is_active: boolean
}
export type Brand = { id: number; name: string; is_active: boolean }

export type Gender = '' | 'men' | 'women' | 'kids' | 'unisex'

/** Money as strings. `sale_price`/`cost_price` are the variant's own values (null = follows product). */
export type Variant = {
  id: number
  product: number
  size: string
  color: string
  sku: string
  barcode: string
  sale_price: string | null
  cost_price?: string | null
  price: string
  effective_cost?: string | null
  low_stock_level: string
  stock: string
  is_active: boolean
}

export type Product = {
  id: number
  name: string
  article_no: string
  category: { id: number; name: string } | null
  brand: { id: number; name: string } | null
  unit: { id: number; name: string; short_name: string; allow_decimal: boolean }
  gender: Gender
  fabric: string
  season: string
  sale_price: string
  cost_price?: string | null
  description: string
  is_active: boolean
  unit_locked: boolean
  cost_missing?: boolean
  total_stock: string
  price_min: string
  price_max: string
  variants: Variant[]
  created_at: string
}

export type StockRow = Variant & {
  product_name: string
  article_no: string
  unit: string
  allow_decimal: boolean
}

export type MovementType =
  'opening' | 'purchase' | 'sale' | 'return' | 'void' | 'transfer_out' | 'transfer_in' | 'adjustment'

export type AdjustReason =
  'damaged' | 'lost' | 'cut_piece_waste' | 'gift_personal' | 'count_correction' | 'found_extra'

export type Movement = {
  id: number
  created_at: string
  variant: number
  sku: string
  product_name: string
  size: string
  color: string
  unit: string
  branch: number
  branch_code: string
  movement_type: MovementType
  reason: AdjustReason | ''
  quantity: string
  balance_after: string
  cost_price?: string | null
  reference: string
  note: string
  user_name: string
}

export const MOVEMENT_LABELS: Record<MovementType, string> = {
  opening: 'Opening stock',
  purchase: 'Received',
  sale: 'Sale',
  return: 'Return',
  void: 'Void',
  transfer_out: 'Sent',
  transfer_in: 'Arrived',
  adjustment: 'Adjustment',
}

export const REASON_LABELS: Record<AdjustReason, string> = {
  damaged: 'Damaged (torn, stained)',
  lost: 'Lost / theft',
  cut_piece_waste: 'Cut piece waste',
  gift_personal: 'Gift / personal use',
  count_correction: 'Count correction',
  found_extra: 'Found extra',
}

/** Reasons that can only take stock out (−) or only put it in (+). */
export const REASONS_OUT: AdjustReason[] = ['damaged', 'lost', 'cut_piece_waste', 'gift_personal']
export const REASONS_IN: AdjustReason[] = ['found_extra']

/** Text for a variant: "M / Black", "Black", or "—". */
export function variantLabel(v: { size: string; color: string }): string {
  return [v.size, v.color].filter(Boolean).join(' / ') || 'One size'
}
