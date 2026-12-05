# Database — StockPulse

PostgreSQL. Money: `DECIMAL(12,2)`. Quantities: `DECIMAL(12,3)`. Every table has `created_at`, `updated_at`. Tables marked **T** have `store_id` (tenant). Rules behind these tables: `docs/BUSINESS_RULES.md`.

## Relations overview

```
Store ─┬─< Branch ─┬─< StockItem >── ProductVariant >── Product >── Category / Brand / Unit
       │           ├─< StockMovement
       │           ├─< Sale ─┬─< SaleItem >── Promotion
       │           │         └─< Payment >── PaymentAccount
       │           └─< Return ──< ReturnItem >── SaleItem
       ├─< User ──< UserBranch >── Branch
       ├─< Customer ──< CustomerLedgerEntry
       │            └─< CustomerPayment ──< PaymentAllocation >── Sale
       ├─< Unit, SizeSet, Color, Category, Brand
       ├─< Promotion ──< PromotionTarget
       ├─< PaymentAccount
       └─< StoreCreditVoucher
```

## tenants

**Store**
| Field | Notes |
|---|---|
| name, phone, address, ntn | |
| currency | always `PKR` (Pakistan only); stored, never shown or editable |
| store_type | `clothing` (default) / `footwear` / `both`. Super Admin only. Decides seeded units/size sets and the "Fabric"/"Material" label |
| tax_rate, prices_include_tax | default 0, true |
| is_active | false = users cannot log in (unpaid) |
| cashier_max_discount_percent | default 10 |
| managers_can_see_cost | default false |
| cashiers_can_give_credit | default true |
| allow_manual_discount_on_promo | default false |
| allow_negative_stock | default false |
| return_days_limit | default 14 |
| receipt_header, receipt_footer | |
| label_mode | `a4_sheet` / `label_printer` |
| label_show_sku | default false |

**Branch** T-ish (store FK): name, code (UNIQUE per store, e.g. `MAIN`), phone, address, is_active.

**DocumentCounter**: branch, doc_type (`sale`, `return`, `transfer`, `payment`), last_number. UNIQUE(branch, doc_type). Locked with `SELECT … FOR UPDATE`.

**PaymentAccount** T: name ("Meezan – Owner", UNIQUE per store), account_type (`cash`, `bank`, `jazzcash`, `easypaisa`, `card`), account_number (display, optional), is_active.

**DemoRecord** (store FK, not a business table): model label (e.g. `sales.sale`), object_id, created_at. UNIQUE(model, object_id). One row for every row `manage.py seed_demo` made; `seed_demo --reset` deletes only these rows and stops (deleting nothing) if the store's own data uses one of them.

**Subscription** (Phase 3): store, plan, status, starts_at, ends_at, max_branches, max_users.

## accounts

**User** (extends `AbstractUser`)
| Field | Notes |
|---|---|
| store | null only for Super Admin |
| role | `owner`, `manager`, `cashier` |
| default_branch | |
| phone | |
| must_change_password | true when created with a temporary password |
| tokens_valid_after | login tokens issued before this time are refused (password change/reset, deactivation) |
| pin (Phase 2) | hashed 4–6 digits for quick till login |

**UserBranch**: user, branch. UNIQUE(user, branch). Owner has implicit access to all branches.

Usernames are unique across the whole platform (not per store). Tip for staff: add the shop name, e.g. `faran.ali`.

## catalog

**Unit** T: name, short_name, allow_decimal. UNIQUE(store, name). Seeded by store type: clothing/both = Piece (no decimal), Meter, Yard; footwear = Piece only.

**SizeSet** T: name, values (JSON list, ordered). Seeded by store type: clothing = Shirt sizes, Pant waist, Kids age, Fabric width; footwear = Men shoes (UK), Women shoes (UK), Kids shoes, Shoes (EU); both = all.

**Color** T: name. UNIQUE(store, lower(name)).

**Category** T: name, parent, default_unit (FK Unit, null), default_size_set (FK SizeSet, null). UNIQUE(store, name).

**Brand** T: name. UNIQUE(store, name).

**Product** T
| Field | Notes |
|---|---|
| name, article_no | article typed by user or auto `A-0001`; UNIQUE per store (case-insensitive) |
| category, brand | nullable |
| unit | FK Unit, **locked after first movement** |
| gender | men / women / kids / unisex |
| fabric, season | text. `fabric` is shown as "Material" in footwear stores (e.g. Leather, Rexine) |
| sale_price | base price |
| cost_price | base cost, **nullable** |
| description, is_active | |

**ProductVariant** T
| Field | Notes |
|---|---|
| product | |
| size, color | text (empty allowed). UNIQUE(product, size, color) |
| sku | auto `ARTICLE-SIZE-COLOR`, editable, UNIQUE per store |
| barcode | auto 12 digits (`2` + store id 3 digits + 8-digit sequence) or factory code, UNIQUE per store |
| sale_price | nullable = product price |
| cost_price | nullable = product cost |
| low_stock_level | decimal |
| is_active | |

## inventory

**StockItem** T: variant, branch, quantity DECIMAL(12,3). UNIQUE(variant, branch).

**StockMovement** T
| Field | Notes |
|---|---|
| variant, branch | PROTECT |
| movement_type | opening, purchase, sale, return, void, transfer_out, transfer_in, adjustment |
| reason | for adjustments: damaged, lost, cut_piece_waste, gift_personal, count_correction, found_extra |
| quantity | + in / − out |
| balance_after | |
| unit_cost | cost at that moment (nullable) |
| reference | bill / return / transfer no. |
| note, user | |

## customers

**Customer** T
| Field | Notes |
|---|---|
| name, phone | phone stored as `03XXXXXXXXX`, UNIQUE per store |
| address, notes | |
| credit_limit | nullable = no limit |
| balance | cached udhaar owed (sum of ledger) |
| total_spent | cached |

**CustomerLedgerEntry** T (khata)
| Field | Notes |
|---|---|
| customer | |
| entry_type | `sale_credit` (+), `payment` (−), `return_credit` (−), `sale_void` (−), `adjustment` (±) |
| amount | + customer owes more, − owes less |
| balance_after | |
| sale, customer_payment, return | optional links |
| note, user | |

**CustomerPayment** T (vasooli)
| Field | Notes |
|---|---|
| number | `P-<BRANCH>-000001` |
| customer, branch | |
| amount, method, account (PaymentAccount) | CHECK amount > 0 |
| reference, slip | slip = photo/PDF of the transfer (jpg, png, webp, pdf; ≤ 5 MB) |
| user | |

**PaymentAllocation**: customer_payment, sale, amount. Shows which bills a payment cleared.

## sales

**Sale** T
| Field | Notes |
|---|---|
| uuid | UNIQUE per store (idempotency) |
| number | `S-MAIN-000001`, UNIQUE per store |
| branch, cashier | |
| customer | nullable; **required when balance_due > 0** |
| customer_name, customer_phone | for walk-in without account |
| status | `completed` / `voided` |
| subtotal | list prices × qty |
| promotion_discount, manual_discount, discount_total | |
| tax_total, total | |
| received_total | all money received at billing |
| change_given | always cash |
| paid_total | money applied to this bill (at billing + later payments) |
| returned_total | refunds/credit from returns (Phase 1B part 3) |
| balance_due | total − paid_total − credit from returns |
| payment_status | `paid` / `partial` / `unpaid` |
| due_date | required when balance_due > 0 |
| note | |
| voided_by, voided_at, void_reason | |

CHECK ≥ 0 on every money field above: subtotal, promotion_discount, manual_discount, discount_total, tax_total, total, received_total, change_given, paid_total, returned_total, balance_due.

**SaleItem**
| Field | Notes |
|---|---|
| sale, variant | |
| product_name, article_no, size, color, sku, barcode, unit_short | snapshot |
| quantity | DECIMAL(12,3) |
| list_price | variant price at sale time |
| promotion, promotion_name | Promotion FK, null (PROTECT); the name is kept on the line as a snapshot |
| promotion_discount, manual_discount | |
| tax_amount | |
| line_total | what the customer pays for this line |
| unit_cost | cost snapshot (nullable = cost missing; reports fall back to current cost and mark it estimated) |
| returned_quantity | |

CHECK quantity > 0; list_price, line_total, returned_quantity ≥ 0.

**Payment** (money received at billing): sale, method (`cash`, `bank`, `jazzcash`, `easypaisa`, `card`, `voucher`, `exchange`), account, amount (CHECK > 0), reference, voucher.

**HeldSale** T: branch, cashier, label, cart JSON.

## returns

**Return** T: number `R-MAIN-000001`, sale, branch, user, refund_total (value of returned items) = udhaar_reduced + exchange_credit + payout, refund_method for the payout (`cash`, `account`, `voucher`), refund_account, voucher (made for a voucher payout), exchange_sale, reason, late_approved.

**ReturnItem**: return, sale_item, quantity (CHECK > 0), refund_amount (CHECK ≥ 0), condition (`restock` / `damaged`).

**StoreCreditVoucher** T: code UNIQUE per store, customer, amount, balance (both CHECK ≥ 0), expires_at, is_active. Spent through sale payments (`Payment.voucher`).

## promotions

**Promotion** T
| Field | Notes |
|---|---|
| name | "Eid Sale" |
| promo_type | `percent`, `amount_off`, `fixed_price` |
| value | 20 (%), 300 (Rs), 1500 (Rs). CHECK value ≥ 0; percent ≤ 100 and value > 0 checked in the service |
| starts_at, ends_at | CHECK ends_at > starts_at. Running when `starts_at ≤ now < ends_at` |
| all_branches | bool; else **PromotionBranch** rows (promotion, branch; UNIQUE) |
| is_active | off = never used (no delete) |
| created_by | user FK, null |

Index (store, is_active, starts_at, ends_at).

**PromotionTarget**: promotion + any of: category (also matches its sub-categories), brand, product, variant (FKs, PROTECT), size (text), color (text). CHECK at least one field filled. A variant matches when all filled fields match (size/color ignore case). A promotion matches when any of its rows matches.

## expenses (Phase 2)

**ExpenseCategory** T, **Expense** T (branch, category, amount, method, account, date, note, user).

## shifts (Phase 2)

**Shift** T (branch, cashier, opened_at, opening_cash, closed_at, expected_cash, counted_cash, difference, note).

## Database CHECK constraints (money and quantity)

Services already refuse bad numbers; the CHECK constraints are a last guard in PostgreSQL so a bug
can never save negative money. Added in `sales.0004`, `customers.0003`, `returns.0002`
(`*_money_checks`); they passed on the demo data before release.

- Never negative: Sale money fields, SaleItem list_price / line_total / returned_quantity,
  ReturnItem refund_amount, StoreCreditVoucher amount / balance.
- Always more than zero: SaleItem quantity, Payment amount, CustomerPayment amount, ReturnItem quantity.
- Not constrained on purpose: StockMovement.quantity (signed: − = stock out) and StockItem.quantity
  (stores may allow negative stock).

## Important indexes

- (store, branch, created_at) on Sale, StockMovement, CustomerPayment
- (store, barcode), (store, sku) on ProductVariant
- (store, phone) on Customer
- (store, payment_status, due_date) on Sale for overdue lists
