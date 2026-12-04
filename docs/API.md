# API — StockPulse (Phase 1)

Base: `/api/v1/`. Auth: `Authorization: Bearer <access>`. Branch: `X-Branch-Id: <id>`. Money as strings (2 decimals), quantities as strings (up to 3 decimals). Errors: `{"code", "message", "fields"}`. Rules: `docs/BUSINESS_RULES.md`.

## Auth and staff
| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/auth/login/` | public | `{username, password}` → tokens + `must_change_password` |
| POST | `/auth/refresh/` | public | New access token |
| POST | `/auth/change-password/` | any | Required on first login |
| GET | `/auth/me/` | any | User, role, store settings, allowed branches |
| GET/POST/PATCH | `/auth/users/` | manager+ | Staff (managers only manage cashiers); `branches: [ids]` |

Stores and owners are created by Super Admin in Django admin (no public signup in Phase 1).

## Store
| Method | Path | Who |
|---|---|---|
| GET/PATCH | `/store/` | read any, change owner |
| GET/POST/PATCH | `/branches/` | read any, change owner |
| GET/POST/PATCH | `/payment-accounts/` | read any, change owner |

## Catalog
| Method | Path | Purpose |
|---|---|---|
| GET/POST/PATCH | `/catalog/units/` | Units (`allow_decimal`) |
| GET/POST/PATCH | `/catalog/size-sets/` | Size sets |
| GET/POST | `/catalog/colors/` | Color list |
| GET/POST/PATCH | `/catalog/categories/` | With `default_unit`, `default_size_set` |
| GET/POST/PATCH | `/catalog/brands/` | |
| GET/POST/PATCH | `/catalog/products/` | Create with grid (below). `?cost_missing=1` (owner) |
| POST | `/catalog/products/{id}/add-variants/` | Add new sizes/colors later (same grid format) |
| GET/PATCH | `/catalog/variants/` | `?q=`, `?product=`, includes branch `stock` |
| GET | `/catalog/variants/lookup/?code=` | Barcode/SKU scan |
| POST | `/catalog/labels/` | `{lines:[{variant, copies}]}` → printable label data |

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
`cost_price` fields are ignored unless the user may see cost.

## Inventory
| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/inventory/stock/` | any | Branch stock, `?low=1` |
| POST | `/inventory/stock/receive/` | manager+ | `{lines:[{variant, quantity}], reference, note}` |
| POST | `/inventory/stock/adjust/` | manager+ | `{variant, quantity_change, reason, note}` |
| POST | `/inventory/stock/transfer/` | manager+ | `{to_branch, lines, note}` |
| GET | `/inventory/movements/` | manager+ | History |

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
