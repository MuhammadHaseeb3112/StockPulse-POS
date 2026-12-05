# Architecture — StockPulse

Business rules live in `docs/BUSINESS_RULES.md`; this file explains how the system is built to follow them.

## 1. Overview

```
 Till PC / tablet (React web app)        Owner (browser / phone)
        └──────────────┬──────────────────────────┘
                       │ HTTPS + JWT + X-Branch-Id
                     Nginx
                       │
            Django + DRF (Gunicorn)
             │          │          │
        PostgreSQL    Redis    Celery workers + Beat (Phase 2: reminders, exports)
```

- One backend serves every store (multi-tenant SaaS).
- Phase 1 is online only. Offline billing (PWA + IndexedDB) comes in Phase 2.
- Screens must work on a low-end PC and on a phone browser (owner dashboard).

## 2. Multi-tenancy and access

- Shared database, shared schema, `store_id` on every business table (`TenantModel`).
- `StoreScopedMixin` filters querysets by `request.user.store_id` and sets the store on create.
- Client-sent foreign keys (variant, branch, category, customer, account) are validated against the user's store.
- `get_branch(request)`: reads `X-Branch-Id` (or the default branch), checks the branch belongs to the store and is in the user's `UserBranch` list (owners: all branches).
- Inactive stores: authentication fails for their users.
- Super Admin (`is_superuser`, no store) works only through Django admin in Phase 1: "Create store + owner" action.
- A test in every app checks that store A never sees or changes store B data.

## 3. Backend apps

| App | Responsibility |
|---|---|
| `core` | `TimeStampedModel`, `TenantModel`, `money()`, `qty()`, `BusinessError` + handler, role permissions, tenancy helpers |
| `accounts` | User (role, branches, must_change_password), login, staff management, Super Admin store creation |
| `tenants` | Store + settings, Branch, DocumentCounter, PaymentAccount |
| `catalog` | Unit, SizeSet, Color, Category, Brand, Product, ProductVariant, product grid create, barcode/SKU, labels |
| `inventory` | StockItem, StockMovement, receive, adjust (reasons), transfer |
| `customers` | Customer, khata ledger, CustomerPayment, PaymentAllocation |
| `promotions` | Promotion, PromotionTarget, price resolver |
| `sales` | Sale, SaleItem, Payment, HeldSale, void |
| `returns` | Return, ReturnItem, StoreCreditVoucher, exchange |
| `reports` | Dashboard, daily, udhaar, profit, voided, adjustments |
| `integrations` | WhatsApp link builder (P1), WhatsApp/SMS API (P2), FBR (P3) |

Inside each app: `models.py`, `services.py` (business actions, `transaction.atomic`), `selectors.py` (reads), `serializers.py`, `views.py` (thin), `urls.py`, `tests/`.

## 4. Key flows

### 4.1 Product create (grid)
`catalog.services.create_product_with_variants()`:
1. Validate category/brand/unit belong to the store; validate sizes/colors.
2. Create Product.
3. For each filled grid cell: create ProductVariant (size, color, price override if different from base, cost override if allowed), generate SKU/barcode, and if qty > 0 call `move_stock(opening)`.
4. Add new colors to the store Color list.
All in one transaction. Quantity must respect the unit's `allow_decimal`.

### 4.2 Price resolution
`promotions.selectors.resolve_price(variant, branch, at)` (one item) or `PromotionFinder(store, branch, at).best(variant)` (a whole bill: running promotions are loaded once):
- list price = variant.sale_price or product.sale_price
- find running promotions (on, `starts_at ≤ at < ends_at`) for this branch (or all branches) whose targets match the variant
- compute the discount for each (`percent`, `amount_off`, `fixed_price`; never below 0, never above the price); pick the **lowest price**; same price → the older promotion
- return `PromoPrice(promotion, discount per unit, price)` or None
- `sales.pricing.price_bill()` uses it for every line; the line's promotion discount = discount per unit × quantity

### 4.3 Sale
`sales.services.create_sale()` in one transaction:
1. Same `uuid` already saved → return it.
2. For each line: resolve price, apply manual discount (check `allow_manual_discount_on_promo` and cashier limit), compute tax, line total. Quantity checked against unit decimals.
3. Bill discount shared across lines by value.
4. Payments: each line ≤ `MAX_PAYMENT_AMOUNT`; received_total ≤ max(10 × total, total + 100,000); change = max(0, received − total), always cash, never from voucher/exchange credit, must be confirmed by the client flag `change_confirmed`.
5. balance_due = total − (received − change). If > 0: customer + due_date required; credit permission and credit limit checked; ledger entry `sale_credit`; customer balance updated.
6. Bill number from DocumentCounter; save Sale, SaleItems (snapshot + unit_cost), Payments.
7. `move_stock(sale)` per line.

### 4.4 Udhaar payment (vasooli)
`customers.services.receive_payment(customer, amount, method, account, allocate_to=None)`:
1. Create CustomerPayment (number `P-…`).
2. Allocate to the chosen bill, or to unpaid bills oldest first; create PaymentAllocation rows; update each Sale `paid_total`, `balance_due`, `payment_status`.
3. Ledger entry `payment` (−amount); update customer balance.
4. Overpayment beyond total owed is rejected (or kept as advance — Phase 2).

### 4.5 Return
`returns.services.create_return()`:
- Qty per line ≤ returnable; days limit unless manager/owner override.
- Refund per unit = line_total / quantity (already after promotions and discounts).
- Condition `restock` → `move_stock(return)`; `damaged` → no restock, recorded for the stock-loss report.
- Refund method: cash/account (money out), voucher (new StoreCreditVoucher), reduce_udhaar (ledger `return_credit`, reduce bill balance first).
- Update `returned_quantity`.

### 4.6 Void
`sales.services.void_sale()`: same day, whole bill, manager/owner, reason; no returns and no later udhaar payments on it. Reverse stock (`void` movement), reverse ledger entry if it was a credit bill, mark VOIDED.

### 4.7 Stock adjust
`inventory.services.adjust_stock(variant, branch, delta or counted, reason, note)` → `move_stock(adjustment)` with `reason` and `unit_cost` saved for the stock-loss report.

## 5. Reports (accrual)

- Sales and profit count on the **bill date**, paid or not.
- Udhaar recovered is reported as money-in, not as sales.
- Queries live in `reports.selectors` (dashboard, daily) and `reports.owner_reports` (udhaar, profit, voided, adjustments); days follow the store time zone (`TIME_ZONE`, Asia/Karachi). Branch scope: the working branch or `?branch=all` (allowed branches).
- Daily money: per method and account; expected cash = cash in − change − cash refunds (− cash expenses in P2).
- Profit: net sales − COGS (from `SaleItem.unit_cost`, minus returned) − stock loss (adjustments at cost). Lines with null `unit_cost` are counted and shown as a warning.

## 6. Printing and sharing

- Bills, return slips and labels are HTML print templates (browser print): A4/A5 in P1, 80/58 mm thermal in P2.
- Labels: Code128 barcode rendered in the browser; A4 sheet grid or single-label size from settings.
- WhatsApp: build a `https://wa.me/<phone>?text=<message>` link with bill details or udhaar reminder (no API needed). PDF/link share of the bill in P1.

## 7. Security

- JWT access (30 min) + refresh (7 days, rotating, blacklisted after use or logout). `StockPulseJWTAuthentication` refuses users of inactive stores, users without a store, and tokens older than `User.tokens_valid_after`; while `must_change_password` is on only me / change-password / logout work.
- Login is rate limited per IP (`LOGIN_RATE`, default 5/min). A username is locked for 15 minutes after 5 wrong passwords (`apps.accounts.lockout`, counts in the Redis cache; a correct login resets it; off on the demo server so the shared demo logins always work).
- Django admin is on a secret path (`ADMIN_URL`); its login has its own lockout per username and per IP (5 wrong → 15 minutes). nginx only forwards that path to Django.
- `/api/schema/` and `/api/docs/` answer only with `DEBUG=True` or for a staff user logged in to the admin; otherwise 404.
- Money input: plain numbers only (`apps.core.fields.PlainDecimalField`, `bad_amount`), payment limits in services, and CHECK constraints in PostgreSQL (docs/DATABASE.md).
- Security headers come from nginx in the frontend container (CSP, Permissions-Policy, X-Frame-Options, nosniff, Referrer-Policy), so they apply behind any proxy. HSTS comes from Caddy.
- Optional Sentry (`SENTRY_DSN`, `VITE_SENTRY_DSN`): reports are scrubbed of passwords, tokens, cookies and phone numbers before they leave (`apps.core.sentry`, `src/lib/sentry.ts`).
- Role checks on every endpoint; limits checked again inside services.
- Cost fields removed in serializers by role/setting.
- Bills, returns, payments and movements are never deleted.
- Secrets in env; HTTPS; daily database backups.

## 8. API rules

Base `/api/v1/`, docs `/api/docs/` (development or staff only). Branch via `X-Branch-Id`. Money as strings with 2 decimals, quantities with up to 3. Errors `{"code", "message", "fields"}`.

## 9. Deployment

Docker Compose: nginx, backend, postgres, redis (+ celery in P2). Optional Sentry, `/api/health/` for the uptime monitor, nightly `pg_dump` (14 days on the server, optional off-server copy with rclone). Full guide: `docs/DEPLOYMENT.md`.
