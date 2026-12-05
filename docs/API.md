# API — StockPulse (Phase 1)

Base: `/api/v1/`. Auth: `Authorization: Bearer <access>`. Branch: `X-Branch-Id: <id>`. Money as strings (2 decimals), quantities as strings (up to 3 decimals). Errors: `{"code", "message", "fields"}`. Rules: `docs/BUSINESS_RULES.md`.

**Numbers in requests** must be plain: `1500` or `1500.50` (a JSON number works too). `1e9`, `NaN`, `Infinity`, `1,000` and the like are refused everywhere (sales, vasooli, returns, stock, products, promotions) with 400 and `fields.<name>`: code `bad_amount` for money fields, `bad_quantity` for quantity fields.

## Auth and staff
| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/auth/login/` | public (5/min per IP) | `{username, password}` → `{access, refresh, must_change_password}` |
| POST | `/auth/refresh/` | public | `{refresh}` → new `{access, refresh}` (refresh tokens rotate) |
| POST | `/auth/change-password/` | any | `{old_password, new_password}` → new `{access, refresh}`; other sessions end |
| POST | `/auth/logout/` | any | `{refresh}` → 204; that refresh token stops working |
| GET/PATCH | `/auth/me/` | any | User, role, store + settings, allowed branches, `permissions`; PATCH: `first_name`, `last_name`, `phone`, `default_branch` |
| GET/POST/PATCH | `/auth/users/` | manager+ | Staff. Owner: managers + cashiers. Manager: cashiers in own branches. `branches: [ids]`, `default_branch`, `is_active`. No delete. POST → `{user, temporary_password}` |
| POST | `/auth/users/{id}/reset-password/` | manager+ | → `{temporary_password}`; user is logged out and must change it |

Login errors (`code`): `no_active_account` (wrong username/password), `store_inactive`, `no_store` (not a store user, e.g. Super Admin), `throttled` (429, more than `LOGIN_RATE` tries a minute from one IP), `too_many_attempts` (429, "Too many wrong passwords. Try again in 15 minutes.": 5 wrong passwords for a username lock it for 15 minutes; a correct login resets the count; not used on the demo server).
On the public demo server (`DEMO_MODE=True`) change-password and staff reset-password return `demo_mode` (403).

Any request can also fail with `store_inactive`, `user_inactive`, `session_ended` (401) or `password_change_required` (403: only `/auth/me/`, `/auth/change-password/` and `/auth/logout/` work until the password is changed).

`/auth/me/` → `permissions`: `is_owner`, `is_manager`, `can_see_cost`, `can_give_credit`, `can_manage_staff`, `can_edit_store`.

Stores and owners are created by Super Admin in Django admin: Stores → **Create store + owner** (no public signup in Phase 1), with a **store type** (`clothing` / `footwear` / `both`). Users → action **Give a temporary password**.

## Store
| Method | Path | Who |
|---|---|---|
| GET/PATCH | `/store/` | read any, change owner (currency is always `PKR` and read-only; `store_type` is read-only, set by Super Admin). Also inside `/auth/me/` → `store` |
| GET/POST/PATCH | `/branches/` | read: owner all, others their allowed branches; change owner. The last active branch cannot be closed (`last_active_branch`) |
| GET/POST/PATCH | `/payment-accounts/` | read any, change owner. `account_type`: cash, bank, jazzcash, easypaisa, card. No delete (`is_active: false`) |

Lists accept `?page=` and `?page_size=` (max 200) where paginated.

## Catalog
| Method | Path | Purpose |
|---|---|---|
Read: any store member. Create/change: manager+. Names are unique per store (case-insensitive). No delete: `is_active: false`.

| Method | Path | Purpose |
|---|---|---|
| GET/POST/PATCH | `/catalog/units/` | Units (`allow_decimal`). Seeded by store type: Piece (pc), Meter (m), Yard / Gaz (yd); footwear = Piece only |
| GET/POST/PATCH | `/catalog/size-sets/` | Size sets (`values` list). Seeded by store type (clothing sets, shoe sets, or both) |
| GET/POST/PATCH | `/catalog/colors/` | Color list (new colors typed in the grid are saved automatically) |
| GET/POST/PATCH | `/catalog/categories/` | With `default_unit`, `default_size_set` |
| GET/POST/PATCH | `/catalog/brands/` | |
| GET/POST/PATCH | `/catalog/products/` | Create with grid (below). Filters `?q=` (name, article, SKU, barcode), `?category=`, `?brand=`, `?is_active=`, `?low_stock=1`, `?cost_missing=1` (only users who may see cost) |
| POST | `/catalog/products/{id}/add-variants/` | Add new sizes/colors later (same grid rows) |
| GET/PATCH | `/catalog/variants/` | `?q=`, `?product=`; includes branch `stock` |
| GET | `/catalog/variants/lookup/?code=` | Exact barcode/SKU scan |
| POST | `/catalog/labels/` | manager+. `{lines:[{variant, copies?}], products?:[ids]}` → label data (below) |

Rules:
- `article_no` is unique per store (case-insensitive). Left empty → auto `A-0001`, `A-0002`…
- SKU is auto `ARTICLE-SIZE-COLOR` (upper case, spaces → `-`), editable, unique per store.
- Barcode is auto 12 digits: `2` + store id (3 digits) + 8-digit sequence; a factory barcode can be typed instead. Unique per store.
- Variant `sale_price`/`cost_price` `null` = follows the product. `effective_price` / `effective_cost` are returned.
- The product unit cannot change once any stock movement exists (`unit_locked`).
- Quantities in whole-number units must be whole (`quantity_must_be_whole`).

Create product (grid):
```json
{
  "name": "Wash & Wear Shirt", "article_no": "WW-101", "category": 3, "unit": 1,
  "sale_price": "1800.00", "cost_price": "1100.00",
  "variants": [
    {"size": "M", "color": "White", "quantity": "10"},
    {"size": "M", "color": "Black", "quantity": "8", "sale_price": "2000.00"},
    {"size": "L", "color": "Navy Blue", "quantity": "3", "sale_price": "2200.00"}
  ]
}
```
`cost_price` fields are ignored unless the user may see cost, and are left out of every response for them.
A cell with `quantity` creates the variant with that opening stock in the current branch (`"0"` = no stock).

Labels: `products` adds every active variant of those products. `copies` left out = default (pieces: current branch stock, rounded down, never below 0; meter/yard: 1). Copies 0–500 each, at most 5,000 labels per request. Response: `{store_name, label_mode, show_sku, lines:[{variant, product_name, article_no, size, color, unit, allow_decimal, price, sku, barcode, stock, copies}]}` — `sku` is empty unless `label_show_sku` is on; cost is never included.

Error codes: `article_taken`, `sku_taken`, `barcode_taken`, `duplicate_variant`, `unit_locked`, `unit_in_use`, `unit_required`, `sizes_required`, `bad_price`, `bad_quantity`, `quantity_must_be_whole`, `variant_not_found`, `store_mismatch`, `empty_lines`, `too_many_labels`.

## Inventory
| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/inventory/stock/` | any | Current branch stock per variant (paginated). `?q=`, `?low=1`, `?product=` |
| POST | `/inventory/stock/receive/` | manager+ | `{lines:[{variant, quantity, unit_cost?}], reference, note}` |
| POST | `/inventory/stock/adjust/` | manager+ | `{variant, reason, note}` plus `quantity_change` (signed) **or** `counted` (for `count_correction`) |
| POST | `/inventory/stock/transfer/` | manager+ | `{to_branch, lines, note}` → `{reference: "T-MAIN-000001"}` |
| GET | `/inventory/movements/` | manager+ | History. `?all_branches=1` (all branches the user may open), `?variant=`, `?movement_type=`, `?reason=`, `?reference=`, `?date_from=`, `?date_to=` |

All stock changes go through `move_stock()` and write a `StockMovement`. Stock may not go below zero unless the store allows it (`allow_negative_stock`).
Adjust reasons that remove stock: `damaged`, `lost`, `cut_piece_waste`, `gift_personal`; that add stock: `found_extra`; `count_correction` sets the counted amount.

Error codes: `empty_lines`, `bad_quantity`, `insufficient_stock`, `inactive_item`, `bad_reason`, `reason_needs_decrease`, `reason_needs_increase`, `no_change`, `same_branch`, `branch_not_allowed`.

## Customers and udhaar
| Method | Path | Purpose |
|---|---|---|
Read and add: any store member. Change (incl. `credit_limit`): manager+. No delete (`is_active: false`).

| Method | Path | Purpose |
|---|---|---|
| GET/POST/PATCH | `/customers/` | `?search=` name or mobile, `?has_balance=1`. Mobile is stored as `03XXXXXXXXX` (accepts +92 / 92 / dashes), unique per store |
| GET | `/customers/{id}/ledger/` | Khata entries, newest first (`sale_credit` +, `payment` −, `return_credit` −, `sale_void` −, `adjustment` ±) |
| GET | `/customers/{id}/bills/` | Bills with paid / balance / status. `?open=1` = only bills with udhaar left |
| GET/POST | `/customers/{id}/payments/` | Vasooli: `{amount, method, account?, reference?, sale?, note?, slip?}` (JSON, or multipart with a slip photo/PDF ≤ 5 MB) → `P-MAIN-000001` with `allocations` |
| GET | `/customers/due/` | Udhaar bills due today or overdue, oldest due date first. `?days=N` also shows bills due in the next N days |
| GET | `/customers/{id}/reminder-link/?sale=` | WhatsApp link with message *(Phase 1C)* |

Vasooli goes to the chosen `sale`, otherwise to the oldest open bills first. It can never be more than what is owed.
Error codes: `bad_phone`, `phone_taken`, `name_required`, `inactive_customer`, `bad_amount`, `amount_too_large` (more than `MAX_PAYMENT_AMOUNT`), `bad_method`, `bad_account`, `account_required`, `nothing_due`, `bill_paid`, `more_than_due`.

## Promotions
| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/promotions/` | manager+ | List; `?status=running\|upcoming\|ended\|off`, `?q=` name |
| POST | `/promotions/` | manager+ | Create (below) |
| GET/PATCH | `/promotions/{id}/` | manager+ | Read / change. `targets` and `branches` replace the old rows when sent. No delete: `is_active: false` |
| GET | `/promotions/{id}/items/` | manager+ | `{count, items}`: active items the targets match, with list price and sale price (first 100) |
| GET | `/promotions/preview/?variant=` | any | `{variant, sku, product_name, size, color, list_price, discount, price, promotion}` in the current branch now. `&at=` (ISO) manager+ |

```json
{
  "name": "Eid Sale",
  "promo_type": "percent",
  "value": "20",
  "starts_at": "2026-12-20T00:00:00+05:00",
  "ends_at": "2026-12-27T23:59:00+05:00",
  "all_branches": false,
  "branches": [1],
  "is_active": true,
  "targets": [{"category": 3}, {"product": 12, "color": "Orange"}, {"variant": 40}]
}
```

- A target row may set any of `category`, `brand`, `product`, `variant`, `size`, `color`; all filled fields must match. A category also covers its sub-categories.
- Output adds `status` (`running`, `upcoming`, `ended`, `off`), `branches` as `[{id, name, code}]` and each target's names and `label` ("Shirts · Orange").
- Billing picks the running promotion with the lowest price per item; no stacking. Bill lines and quotes return `promotion` (id) and `promotion_name`.

Error codes: `name_required`, `bad_promo_type`, `bad_value`, `dates_required`, `bad_dates`, `targets_required`, `too_many_targets`, `empty_target`, `invalid_category`, `invalid_brand`, `invalid_product`, `invalid_variant`, `variant_not_in_product`, `branches_required`, `invalid_branch`, `variant_not_found`, `bad_date`.

## Sales
| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/sales/quote/` | any | `{items, bill_discount}` → server totals per line and for the bill (nothing saved) |
| POST | `/sales/` | any | Create sale (below). 201 new bill; 200 when the same `uuid` was already saved |
| GET | `/sales/` | any | Current branch bills; `?date=YYYY-MM-DD`, `?status=`, `?payment_status=`, `?customer=`, `?q=` (number, customer name/mobile) |
| GET | `/sales/{id}/` | any | Full bill with items, payments, `later_payments` (print / reprint / WhatsApp) |
| GET | `/sales/by-number/{number}/` | any | For returns (case-insensitive) |
| POST | `/sales/{id}/void/` | manager+ | `{reason}` |
| GET/POST | `/sales/held/` | any | Held bills of the current branch `{label, cart}` (max 50) |
| DELETE | `/sales/held/{id}/` | any | Resume / drop a held bill |

```json
{
  "uuid": "6f1c0c1e-6b0a-4c2e-9d5c-2f0e9f2a7b11",
  "items": [
    {"variant": 12, "quantity": "1", "manual_discount": "0.00"},
    {"variant": 40, "quantity": "2.5"}
  ],
  "bill_discount": "0.00",
  "payments": [
    {"method": "jazzcash", "account": 2, "amount": "4000.00", "reference": "TX55412"}
  ],
  "change_confirmed": true,
  "customer": 7,
  "customer_name": "", "customer_phone": "",
  "due_date": "2026-12-10",
  "note": ""
}
```
Rules:
- Line: list price × quantity → promotion (Phase 1C) → manual discount (line `manual_discount` + its share of `bill_discount`, shared by value) → tax (`tax_rate`; included in the price or added, by store setting).
- Cashier: total manual discount ≤ `cashier_max_discount_percent` of the price; manager/owner have no limit.
- `customer` (id) or `customer_name` + `customer_phone` (finds or creates the customer by mobile).
- Money received above the total is change, always given back in **cash**; the till must send `change_confirmed: true` (error `change_not_confirmed` has `fields.change`).
- Limits: one payment line ≤ `MAX_PAYMENT_AMOUNT` (default Rs 10,000,000); total received ≤ 10 × bill total, but bill total + Rs 100,000 is always allowed (`amount_too_large`). Voucher/exchange credit never becomes change (`voucher_no_change`).
- Anything left unpaid is udhaar: needs a customer, `due_date` (today or later), credit permission, and stays within `credit_limit` unless a manager/owner bills it.
- Stock is taken at once (`sale` movement with cost at that moment). Void: same day, whole bill, manager/owner, reason; stock comes back (`void` movement) and udhaar is reversed.

Error codes: `empty_bill`, `bad_quantity`, `quantity_must_be_whole`, `bad_discount`, `discount_limit`, `discount_on_promotion`, `bad_amount`, `bad_method`, `bad_account`, `account_required`, `customer_required`, `customer_not_found`, `bad_phone`, `due_date_required`, `bad_due_date`, `credit_not_allowed`, `credit_limit`, `change_not_confirmed`, `amount_too_large`, `voucher_no_change`, `insufficient_stock`, `inactive_item`, `variant_not_found`, `void_too_late`, `void_has_returns`, `void_has_payments`, `already_voided`, `reason_required`, `too_many_held`.

## Returns
Everyone can return. A bill older than `return_days_limit` days needs a manager/owner (`late_approved`).

| Method | Path | Purpose |
|---|---|---|
| POST | `/returns/preview/` | `{sale, items}` → refund per line, `refund_total`, `udhaar_reduced`, `available`, `late` (nothing saved) |
| POST | `/returns/` | `{sale, items:[{sale_item, quantity, condition}], refund_method?, refund_account?, reason?}` → `R-MAIN-000001` |
| POST | `/returns/exchange/` | Same as a return plus `new_sale` (same shape as `POST /sales/`) → `{return, sale}` |
| GET | `/returns/` | Current branch returns; `?sale=` |
| GET | `/returns/{id}/` | Return slip data (items, refund parts, voucher) |
| GET | `/returns/vouchers/{code}/` | Voucher balance (code is case-insensitive) |

- `condition`: `restock` (stock comes back, `return` movement) or `damaged` (no stock).
- Refund per line = what was paid for it after discounts; the last units of a line get exactly what is left.
- A bill with udhaar left: the refund first reduces that udhaar (`udhaar_reduced`, khata `return_credit`).
- The rest (`payout`) needs `refund_method`: `cash`, `account` (+ `refund_account`), or `voucher` (a new store credit voucher, code like `V7KQ3M2X`).
- Exchange: the return's value pays the new bill first (`exchange_credit`, payment method `exchange` on the new bill); the customer pays any difference with normal payments, or any leftover is paid out by `refund_method`. Exchange bills cannot be voided.
- Vouchers are spent at the till as a payment `{method: "voucher", voucher_code, amount}`; never given back as cash. Voiding that bill puts the money back on the voucher.

Error codes: `return_voided`, `return_too_late`, `empty_lines`, `item_not_on_bill`, `duplicate_line`, `bad_condition`, `bad_quantity`, `quantity_must_be_whole`, `too_much_returned`, `refund_method_required`, `account_required`, `bad_account`, `voucher_not_found`, `voucher_expired`, `voucher_balance`, `voucher_no_change`, `void_has_exchange`.

## Reports
| Method | Path | Who |
|---|---|---|
| GET | `/reports/dashboard/` | manager+ (profit parts owner only) |
| GET | `/reports/daily/?date=` | manager+ |
| GET | `/reports/udhaar/` | manager+ |
| GET | `/reports/profit/?from=&to=&group_by=` | owner |
| GET | `/reports/voided/`, `/reports/adjustments/` | owner |

**Branches in reports:** the working branch (`X-Branch-Id`) by default; `?branch=all` = every branch the user may see (owner: the whole store).

**Dashboard** `GET /reports/dashboard/?branch=all&days=7|30` → 
- `date`, `scope` (`branch` / `all`), `branches` `[{id, name, code}]`
- `today`, `yesterday`: `sales` (bills of the day, voided not counted), `bills`, `returns`, `returns_count`, `net_sales` (sales − returns), `received_at_billing` (all methods), `udhaar_given` (left unpaid on the day's bills), `udhaar_recovered` (later payments: money in, not sales), `money_in` (payments at billing without vouchers / exchange credit − change + udhaar recovered), `voided_count`
- `market_udhaar` `{amount, customers}`: what all customers owe (whole store)
- `low_stock`: items at or below their low-stock level, counted per branch
- `due` `{today_count, today_amount, overdue_count, overdue_amount, bills}`: udhaar bills due today or late, oldest first (first 20, same shape as `GET /sales/`)
- `days`, `series` `[{date, sales, returns, net_sales}]` oldest first, every day included; `top_categories` `[{category, name, sales, quantity}]` (top 5 by what customers paid)
- `profit`: owner only (else `null`): today's `{gross_profit, net_profit, margin, missing_cost_lines}`

**Date ranges** (`profit`, `voided`, `adjustments`): `?from=&to=` (YYYY-MM-DD); default = first day of this month to today; at most 366 days; no future dates. Days follow the store time zone.

**Daily** `GET /reports/daily/?date=YYYY-MM-DD` (default today) →
- `summary`: same fields as the dashboard's `today`
- `methods` `[{method, label, at_billing, recovered, change, refunds, net}]`: cash is always listed; `change` is cash only; `refunds` = return payouts in cash or from an account of that type
- `accounts` `[{account, name, account_type, at_billing, recovered, refunds, net}]`
- `cash` `{at_billing, recovered, change_given, refunds, expected}`: expected = cash at billing + cash recovered − change − cash refunds (opening cash and expenses not included)
- `vouchers` `{issued, spent}`, `exchange_credit`, `discounts` `{promotion, manual, tax}`
- `cashiers` `[{cashier, name, bills, sales, cash_in}]` (cash_in = cash on their bills − change)
- Voided bills are left out.

**Udhaar** `GET /reports/udhaar/?status=overdue|due_today|not_due&q=` →
- `total` `{amount, bills, customers}` (after the filters)
- `aging` `[{key, label, bills, amount}]`: `not_due`, `due_today`, `late_1_30`, `late_31_60`, `late_61_90`, `late_90` (always all bills, filters not applied)
- `customers` `[{customer, name, phone, balance, oldest_due_date, max_days_late, bills: [{id, number, created_at, branch_code, total, paid_total, balance_due, due_date, days_late}]}]`, most late first (max 500 customers, 50 bills each)

**Profit** (owner) `GET /reports/profit/?from=&to=&group_by=day|month|branch|category|brand|product|cashier|promotion` →
- `total`: `sales`, `returns`, `net_sales`, `tax`, `cogs`, `gross_profit`, `margin` (% of revenue without tax, null when none), `missing_cost_lines`, `missing_cost_sales`, `stock_loss`, `net_profit`
- `stock_loss`: `adjustments`, `by_reason` `[{reason, label, amount}]`, `damaged_returns`, `missing_cost_moves`, `count_difference` (+ found / − missing, at cost; not in the loss)
- `rows` (with `group_by`): `[{key, label, sales, returns, net_sales, tax, cogs, gross_profit, margin, missing_cost_lines}]`; day/month in date order, others by gross profit

**Voided** (owner) `GET /reports/voided/` → `total` `{count, amount}`, `by_user` `[{name, count, amount}]`, `bills` `[{id, number, branch_code, created_at, voided_at, cashier_name, voided_by_name, customer_name, total, void_reason, minutes_after}]` (by void date).

**Adjustments** (owner) `GET /reports/adjustments/?reason=` → `total` `{count, value, missing_cost}`, `by_reason` `[{reason, label, count, value}]`, `rows` `[{id, created_at, branch_code, product_name, sku, size, color, unit, quantity, unit_cost, value, reason, note, user_name}]` (value = quantity × cost; − = stock out).

Error codes: `bad_date`, `future_date`, `bad_range`, `range_too_long`, `bad_status`, `bad_group_by`.

`GET /api/health/` → `{"status": "ok"}` (public; used by Docker and the uptime monitor)

## API schema and Swagger docs
`/api/schema/` and `/api/docs/` are open only with `DEBUG=True` (development). In production they return 404, except for a staff user who is logged in to the Django admin (Super Admin). The Django admin itself is on the secret path `ADMIN_URL` (default `admin/` only for local work).
