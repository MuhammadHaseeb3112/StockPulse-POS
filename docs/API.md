# API — StockPulse (Phase 1)

Base: `/api/v1/`. Auth: `Authorization: Bearer <access>`. Branch: `X-Branch-Id: <id>`. Money as strings (2 decimals), quantities as strings (up to 3 decimals). Errors: `{"code", "message", "fields"}`. Rules: `docs/BUSINESS_RULES.md`.

## Auth and staff
| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/auth/login/` | public (20/min) | `{username, password}` → `{access, refresh, must_change_password}` |
| POST | `/auth/refresh/` | public | `{refresh}` → new `{access, refresh}` (refresh tokens rotate) |
| POST | `/auth/change-password/` | any | `{old_password, new_password}` → new `{access, refresh}`; other sessions end |
| POST | `/auth/logout/` | any | `{refresh}` → 204; that refresh token stops working |
| GET/PATCH | `/auth/me/` | any | User, role, store + settings, allowed branches, `permissions`; PATCH: `first_name`, `last_name`, `phone`, `default_branch` |
| GET/POST/PATCH | `/auth/users/` | manager+ | Staff. Owner: managers + cashiers. Manager: cashiers in own branches. `branches: [ids]`, `default_branch`, `is_active`. No delete. POST → `{user, temporary_password}` |
| POST | `/auth/users/{id}/reset-password/` | manager+ | → `{temporary_password}`; user is logged out and must change it |

Login errors (`code`): `no_active_account` (wrong username/password), `store_inactive`, `no_store` (not a store user, e.g. Super Admin), `throttled`.
Any request can also fail with `store_inactive`, `user_inactive`, `session_ended` (401) or `password_change_required` (403: only `/auth/me/`, `/auth/change-password/` and `/auth/logout/` work until the password is changed).

`/auth/me/` → `permissions`: `is_owner`, `is_manager`, `can_see_cost`, `can_give_credit`, `can_manage_staff`, `can_edit_store`.

Stores and owners are created by Super Admin in Django admin: Stores → **Create store + owner** (no public signup in Phase 1). Users → action **Give a temporary password**.

## Store
| Method | Path | Who |
|---|---|---|
| GET/PATCH | `/store/` | read any, change owner (currency is always `PKR` and read-only) |
| GET/POST/PATCH | `/branches/` | read: owner all, others their allowed branches; change owner. The last active branch cannot be closed (`last_active_branch`) |
| GET/POST/PATCH | `/payment-accounts/` | read any, change owner. `account_type`: cash, bank, jazzcash, easypaisa, card. No delete (`is_active: false`) |

Lists accept `?page=` and `?page_size=` (max 200) where paginated.

## Catalog
| Method | Path | Purpose |
|---|---|---|
Read: any store member. Create/change: manager+. Names are unique per store (case-insensitive). No delete: `is_active: false`.

| Method | Path | Purpose |
|---|---|---|
| GET/POST/PATCH | `/catalog/units/` | Units (`allow_decimal`). Seeded per store: Piece (pc), Meter (m), Yard / Gaz (yd) |
| GET/POST/PATCH | `/catalog/size-sets/` | Size sets (`values` list). Seeded: Shirt sizes, Pant waist, Kids age, Fabric width |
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
| GET/POST/PATCH | `/customers/` | `?search=` name/phone, `?has_balance=1` |
| GET | `/customers/{id}/ledger/` | Khata entries |
| GET | `/customers/{id}/bills/` | Bills with paid / balance / status |
| POST | `/customers/{id}/payments/` | Vasooli: `{amount, method, account, reference, sale?}` (multipart for slip image) |
| GET | `/customers/due/` | Due today / overdue |
| GET | `/customers/{id}/reminder-link/?sale=` | WhatsApp link with message |

## Promotions
| Method | Path | Who |
|---|---|---|
| GET/POST/PATCH | `/promotions/` | manager+ (`targets` nested) |
| GET | `/promotions/preview/?variant=` | Price after promotion |

## Sales
| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/sales/` | any | Create sale (below) |
| GET | `/sales/` | any | Branch bills; `?date=`, `?status=`, `?payment_status=` |
| GET | `/sales/{id}/` | any | Full bill (print / reprint / WhatsApp) |
| GET | `/sales/by-number/{number}/` | any | For returns |
| POST | `/sales/{id}/void/` | manager+ | `{reason}` |
| GET/POST/DELETE | `/sales/held/` | any | Held bills |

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
  "due_date": "2026-12-10",
  "note": ""
}
```
Error codes: `empty_bill`, `bad_quantity`, `bad_discount`, `discount_limit`, `customer_required`, `due_date_required`, `credit_not_allowed`, `credit_limit`, `change_not_confirmed`, `insufficient_stock`, `inactive_item`, `void_too_late`, `void_has_payments`, `already_voided`.

## Returns
| Method | Path | Purpose |
|---|---|---|
| POST | `/returns/` | `{sale, items:[{sale_item, quantity, condition}], refund_method, refund_account?, reason}` |
| POST | `/returns/exchange/` | Return lines + new sale lines + payments |
| GET | `/returns/` | Branch returns |
| GET | `/returns/vouchers/{code}/` | Voucher balance |

## Reports
| Method | Path | Who |
|---|---|---|
| GET | `/reports/dashboard/` | manager+ (profit parts owner only) |
| GET | `/reports/daily/?date=` | manager+ |
| GET | `/reports/udhaar/` | manager+ |
| GET | `/reports/profit/?from=&to=&group_by=` | owner |
| GET | `/reports/voided/`, `/reports/adjustments/` | owner |

`GET /api/health/` → `{"status": "ok"}`
