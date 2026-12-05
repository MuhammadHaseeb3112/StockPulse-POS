/** Shapes returned by the StockPulse API (docs/API.md). Money and percents are strings. */

export type Role = 'owner' | 'manager' | 'cashier'

export type BranchMini = { id: number; name: string; code: string }

export type Branch = BranchMini & {
  phone: string
  address: string
  is_active: boolean
}

export type LabelMode = 'a4_sheet' | 'label_printer'

/** Set by Super Admin only. Decides default size sets and a few labels. */
export type StoreType = 'clothing' | 'footwear' | 'both'

export type Store = {
  id: number
  name: string
  phone: string
  address: string
  ntn: string
  currency: 'PKR'
  store_type: StoreType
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

// ------------------------------------------------------------------ sales and udhaar

export type PaymentMethod = PaymentAccountType | 'voucher' | 'exchange'
export type PaymentStatus = 'paid' | 'partial' | 'unpaid'
export type SaleStatus = 'completed' | 'voided'

export const METHOD_LABELS: Record<PaymentMethod, string> = {
  cash: 'Cash',
  bank: 'Bank',
  jazzcash: 'JazzCash',
  easypaisa: 'EasyPaisa',
  card: 'Card',
  voucher: 'Voucher',
  exchange: 'Exchange credit',
}

export const PAYMENT_STATUS_LABELS: Record<PaymentStatus, string> = {
  paid: 'Paid',
  partial: 'Part paid',
  unpaid: 'Unpaid',
}

export type Customer = {
  id: number
  name: string
  phone: string
  address: string
  notes: string
  credit_limit: string | null
  balance: string
  total_spent: string
  is_active: boolean
  created_at: string
}

export type LedgerEntryType = 'sale_credit' | 'payment' | 'return_credit' | 'sale_void' | 'adjustment'

export const LEDGER_LABELS: Record<LedgerEntryType, string> = {
  sale_credit: 'Bill on udhaar',
  payment: 'Payment received',
  return_credit: 'Return',
  sale_void: 'Bill voided',
  adjustment: 'Correction',
}

export type LedgerEntry = {
  id: number
  entry_type: LedgerEntryType
  amount: string
  balance_after: string
  sale: number | null
  sale_number: string
  customer_payment: number | null
  payment_number: string
  note: string
  user_name: string
  created_at: string
}

export type CustomerPayment = {
  id: number
  number: string
  customer: number
  customer_name: string
  amount: string
  method: PaymentMethod
  account: number | null
  account_name: string
  reference: string
  slip: string | null
  note: string
  user_name: string
  created_at: string
  allocations: Array<{ sale: number; sale_number: string; amount: string }>
}

export type SaleListRow = {
  id: number
  number: string
  created_at: string
  branch: number
  branch_code: string
  cashier_name: string
  customer: number | null
  customer_name: string
  customer_phone: string
  status: SaleStatus
  total: string
  paid_total: string
  balance_due: string
  payment_status: PaymentStatus
  due_date: string | null
}

export type SaleItem = {
  id: number
  variant: number
  product_name: string
  article_no: string
  size: string
  color: string
  sku: string
  barcode: string
  unit_short: string
  allow_decimal: boolean
  quantity: string
  list_price: string
  promotion: number | null
  promotion_name: string
  promotion_discount: string
  manual_discount: string
  tax_amount: string
  line_total: string
  returned_quantity: string
}

export type SalePayment = {
  id: number
  method: PaymentMethod
  account: number | null
  account_name: string
  amount: string
  reference: string
}

export type Sale = SaleListRow & {
  uuid: string
  branch_name: string
  subtotal: string
  promotion_discount: string
  manual_discount: string
  discount_total: string
  tax_total: string
  received_total: string
  change_given: string
  returned_total: string
  note: string
  items: SaleItem[]
  payments: SalePayment[]
  later_payments: Array<{ number: string; created_at: string; method: PaymentMethod; amount: string }>
  returns: Array<{ id: number; number: string; created_at: string; refund_total: string }>
  voided_at: string | null
  voided_by_name: string
  void_reason: string
}

export type QuoteLine = {
  variant: number
  quantity: string
  list_price: string
  gross: string
  promotion: number | null
  promotion_name: string
  promotion_discount: string
  manual_discount: string
  tax_amount: string
  line_total: string
}

export type Quote = {
  lines: QuoteLine[]
  subtotal: string
  promotion_discount: string
  manual_discount: string
  discount_total: string
  tax_total: string
  total: string
}

// ------------------------------------------------------------------ returns

export type ItemCondition = 'restock' | 'damaged'
export type RefundMethod = 'cash' | 'account' | 'voucher'

export type Voucher = {
  id: number
  code: string
  customer: number | null
  customer_name: string
  amount: string
  balance: string
  expires_at: string | null
  is_active: boolean
  created_at: string
}

export type ReturnPreview = {
  lines: Array<{ sale_item: number; quantity: string; refund_amount: string; condition: ItemCondition }>
  refund_total: string
  udhaar_reduced: string
  available: string
  late: boolean
}

export type SaleReturn = {
  id: number
  number: string
  created_at: string
  sale: number
  sale_number: string
  customer_name: string
  customer_phone: string
  branch_name: string
  user_name: string
  refund_total: string
  udhaar_reduced: string
  exchange_credit: string
  payout: string
  refund_method: RefundMethod | ''
  refund_account: number | null
  refund_account_name: string
  voucher: Voucher | null
  exchange_sale: number | null
  exchange_sale_number: string
  reason: string
  late_approved: boolean
  items: Array<{
    id: number
    sale_item: number
    product_name: string
    size: string
    color: string
    sku: string
    unit_short: string
    quantity: string
    refund_amount: string
    condition: ItemCondition
  }>
}

// --------------------------------------------------------------- promotions

export type PromoType = 'percent' | 'amount_off' | 'fixed_price'
export type PromoStatus = 'running' | 'upcoming' | 'ended' | 'off'

export type PromotionTarget = {
  id: number
  category: number | null
  category_name: string
  brand: number | null
  brand_name: string
  product: number | null
  product_name: string
  article_no: string
  variant: number | null
  variant_sku: string
  size: string
  color: string
  label: string
}

export type Promotion = {
  id: number
  name: string
  promo_type: PromoType
  value: string
  starts_at: string
  ends_at: string
  all_branches: boolean
  branches: BranchMini[]
  is_active: boolean
  status: PromoStatus
  targets: PromotionTarget[]
  created_at: string
  updated_at: string
}

export type PromoPriceRow = {
  variant: number
  sku: string
  product_name: string
  size: string
  color: string
  list_price: string
  discount: string
  price: string
  promotion: { id: number; name: string; promo_type: PromoType; value: string; ends_at: string } | null
}

// ------------------------------------------------------------------ reports

export type DayTotals = {
  sales: string
  bills: number
  returns: string
  returns_count: number
  net_sales: string
  received_at_billing: string
  udhaar_given: string
  udhaar_recovered: string
  money_in: string
  voided_count: number
}

export type Dashboard = {
  date: string
  scope: 'branch' | 'all'
  branches: BranchMini[]
  today: DayTotals
  yesterday: DayTotals
  market_udhaar: { amount: string; customers: number }
  low_stock: number
  due: {
    today_count: number
    today_amount: string
    overdue_count: number
    overdue_amount: string
    bills: SaleListRow[]
  }
  days: number
  series: Array<{ date: string; sales: string; returns: string; net_sales: string }>
  top_categories: Array<{ category: number | null; name: string; sales: string; quantity: string }>
  /** Owner only, else null. */
  profit: {
    gross_profit: string
    net_profit: string
    margin: string | null
    missing_cost_lines: number
  } | null
}

type Scoped = { scope: 'branch' | 'all'; branches: BranchMini[] }

export type MoneyRow = {
  at_billing: string
  recovered: string
  refunds: string
  net: string
}

export type DailyReport = Scoped & {
  date: string
  summary: DayTotals
  methods: Array<MoneyRow & { method: string; label: string; change: string }>
  accounts: Array<MoneyRow & { account: number; name: string; account_type: string }>
  cash: { at_billing: string; recovered: string; change_given: string; refunds: string; expected: string }
  vouchers: { issued: string; spent: string }
  exchange_credit: string
  discounts: { promotion: string; manual: string; tax: string }
  cashiers: Array<{ cashier: number; name: string; bills: number; sales: string; cash_in: string }>
}

export type UdhaarStatus = '' | 'overdue' | 'due_today' | 'not_due'

export type UdhaarBill = {
  id: number
  number: string
  created_at: string
  branch_code: string
  total: string
  paid_total: string
  balance_due: string
  due_date: string | null
  days_late: number
}

export type UdhaarCustomerRow = {
  customer: number | null
  name: string
  phone: string
  balance: string
  oldest_due_date: string | null
  max_days_late: number
  bills: UdhaarBill[]
}

export type UdhaarReport = Scoped & {
  date: string
  total: { amount: string; bills: number; customers: number }
  aging: Array<{ key: string; label: string; bills: number; amount: string }>
  customers: UdhaarCustomerRow[]
}

export type ProfitGroup =
  'day' | 'month' | 'branch' | 'category' | 'brand' | 'product' | 'cashier' | 'promotion'

export type ProfitRow = {
  sales: string
  returns: string
  net_sales: string
  tax: string
  cogs: string
  gross_profit: string
  margin: string | null
  missing_cost_lines: number
}

export type ProfitReport = Scoped & {
  from: string
  to: string
  group_by: ProfitGroup | ''
  total: ProfitRow & { stock_loss: string; net_profit: string; missing_cost_sales: string }
  stock_loss: {
    adjustments: string
    by_reason: Array<{ reason: string; label: string; amount: string }>
    damaged_returns: string
    missing_cost_moves: number
    count_difference: string
  }
  rows: Array<ProfitRow & { key: string; label: string }>
}

export type VoidedReport = Scoped & {
  from: string
  to: string
  total: { count: number; amount: string }
  by_user: Array<{ name: string; count: number; amount: string }>
  bills: Array<{
    id: number
    number: string
    branch_code: string
    created_at: string
    voided_at: string
    cashier_name: string
    voided_by_name: string
    customer_name: string
    total: string
    void_reason: string
    minutes_after: number | null
  }>
}

export type AdjustmentsReport = Scoped & {
  from: string
  to: string
  total: { count: number; value: string; missing_cost: number }
  by_reason: Array<{ reason: string; label: string; count: number; value: string }>
  rows: Array<{
    id: number
    created_at: string
    branch_code: string
    product_name: string
    sku: string
    size: string
    color: string
    unit: string
    quantity: string
    unit_cost: string | null
    value: string | null
    reason: string
    note: string
    user_name: string
  }>
}
