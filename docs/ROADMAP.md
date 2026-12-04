# Roadmap — StockPulse

Tick a box only when the task is built **and tested**. Work in order. Rules: `docs/BUSINESS_RULES.md`.

## Phase 0 — Setup
- [x] Repo, folder structure, `.gitignore`, `.env.example`
- [x] Django project (`config/`, `apps/`), settings from env
- [x] PostgreSQL + Redis in Docker Compose (SQLite allowed for quick local runs)
- [x] React + Vite + TypeScript + Tailwind, API client with JWT refresh and `X-Branch-Id`
- [x] Design system from `docs/UI_DESIGN.md`: tokens, fonts, layout shell (sidebar / bottom nav), base components, lazy 3D login scene
- [x] Core: `TenantModel`, `money()`, `BusinessError` + error handler, role permissions, `get_branch()`
- [ ] Ruff, ESLint, Prettier; GitHub repo and CI running tests — *tools and `.github/workflows/ci.yml` done and checked locally; tick after the GitHub repo is created and the first CI run is green*

## Phase 1A — Foundation and products
- [ ] Super Admin: create store + branch + owner with temporary password (Django admin action)
- [ ] Login, must-change-password, me endpoint, store inactive block
- [ ] Roles ladder, UserBranch, staff management (owner/manager rules)
- [ ] Store settings (incl. cost visibility, credit, discount limit, labels)
- [ ] Payment accounts
- [ ] Units (seeded, custom, decimal rule, unit lock)
- [ ] Size sets, colors, categories (default unit + size set), brands
- [ ] Product + variants with grid (quantity, price, cost), SKU/barcode generation
- [ ] Cost hiding in serializers by role/setting
- [ ] Product list with variants, filters (low stock, cost missing)
- [ ] Stock: `move_stock()`, receive, adjust with reasons, transfer, history, low stock
- [ ] Barcode labels (A4 sheet + label printer, editable copies)
- [ ] Frontend screens for all of the above
- [ ] Tests: tenancy, roles, cost hiding, unit rules, stock

## Phase 1B — Billing, udhaar, returns
- [ ] Billing calculation service (list price → promotion → manual discount → tax)
- [ ] Payments with accounts, split, overpayment change in cash
- [ ] Udhaar: customer, due date, balance, payment status, credit limit
- [ ] Customers and khata ledger
- [ ] Receive payment (vasooli) with allocation to bills
- [ ] Hold / resume, void
- [ ] Returns (partial/full, condition, refund methods incl. reduce udhaar), exchange, vouchers
- [ ] Bill print (A4/A5) and WhatsApp share; return slip
- [ ] POS billing screen (keyboard-friendly), returns screen, customers/khata screens
- [ ] Tests: totals, discounts, change, udhaar balances, allocations, returns, void

## Phase 1C — Promotions, reports, launch
- [ ] Promotions with targets, best-price rule, promotion screen
- [ ] Dashboard (sales, returns, udhaar given/recovered, due today/overdue)
- [ ] Daily report (methods, accounts, expected cash)
- [ ] Udhaar outstanding report + WhatsApp reminder button
- [ ] Profit report (gross profit, stock loss, cost-missing warning, groupings)
- [ ] Voided bills and adjustments reports
- [ ] Deploy (HTTPS, daily backups), demo store
- [ ] Pilot with 2–3 shops in Khanpur for 2 weeks, fix issues

## Phase 2 — Full store management
- [ ] Thermal receipts 80/58 mm, cash drawer, card machine method
- [ ] Cashier PIN login
- [ ] Offline billing (PWA + IndexedDB outbox)
- [ ] Automatic udhaar reminders (WhatsApp / SMS / email) with Celery background jobs
- [ ] Expenses, cash book, shifts with cash counting
- [ ] Suppliers and purchase orders
- [ ] Loyalty points, salesman commission
- [ ] Buy X get Y, coupons
- [ ] Product images, Excel import/export, bulk price change
- [ ] More reports and Excel/PDF export, audit log, Urdu receipt

## Phase 3 — SaaS and growth
- [ ] Subscription plans, payments, renewal reminders
- [ ] Public signup with free trial
- [ ] Super Admin panel
- [ ] FBR POS integration
- [ ] Transfers with sent/received steps
- [ ] Marketing website

## Phase 4 — Later
- [ ] Owner mobile app
- [ ] Online store sync (Daraz / Shopify / WooCommerce)
- [ ] Customer display, AI insights
