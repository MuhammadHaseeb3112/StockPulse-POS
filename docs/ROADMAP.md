# Roadmap — StockPulse

Tick a box only when the task is built **and tested**. Work in order. Rules: `docs/BUSINESS_RULES.md`.

## Phase 0 — Setup
- [x] Repo, folder structure, `.gitignore`, `.env.example`
- [x] Django project (`config/`, `apps/`), settings from env
- [x] PostgreSQL + Redis in Docker Compose (PostgreSQL only, also for local work and tests)
- [x] React + Vite + TypeScript + Tailwind, API client with JWT refresh and `X-Branch-Id`
- [x] Design system from `docs/UI_DESIGN.md`: tokens, fonts, layout shell (sidebar / bottom nav), base components, lazy 3D login scene
- [x] Core: `TenantModel`, `money()`, `BusinessError` + error handler, role permissions, `get_branch()`
- [x] Ruff, ESLint, Prettier; GitHub repo and CI running tests

## Phase 1A — Foundation and products
- [x] Super Admin: create store + branch + owner with temporary password (Django admin action)
- [x] Login, must-change-password, me endpoint, store inactive block
- [x] Roles ladder, UserBranch, staff management (owner/manager rules)
- [x] Store settings (incl. cost visibility, credit, discount limit, labels)
- [x] Payment accounts
- [x] Units (seeded, custom, decimal rule, unit lock)
- [x] Size sets, colors, categories (default unit + size set), brands
- [x] Product + variants with grid (quantity, price, cost), SKU/barcode generation
- [x] Cost hiding in serializers by role/setting
- [x] Product list with variants, filters (low stock, cost missing)
- [x] Stock: `move_stock()`, receive, adjust with reasons, transfer, history, low stock
- [x] Barcode labels (A4 sheet + label printer, editable copies)
- [x] Frontend screens for all of the above
- [x] Tests: tenancy, roles, cost hiding, unit rules, stock, labels

## Phase 1B — Billing, udhaar, returns
- [x] Billing calculation service (list price → promotion → manual discount → tax)
- [x] Payments with accounts, split, overpayment change in cash
- [x] Udhaar: customer, due date, balance, payment status, credit limit
- [x] Customers and khata ledger
- [x] Receive payment (vasooli) with allocation to bills
- [x] Hold / resume, void
- [x] Returns (partial/full, condition, refund methods incl. reduce udhaar), exchange, vouchers
- [x] Bill print (A4/A5) and WhatsApp share; return slip
- [x] POS billing screen (keyboard-friendly), returns screen, customers/khata screens
- [x] Tests: totals, discounts, change, udhaar balances, allocations, returns, void

## Phase 1C — Promotions, reports, launch
- [x] Promotions with targets, best-price rule, promotion screen
- [x] Dashboard (sales, returns, udhaar given/recovered, due today/overdue)
- [x] Store type (Clothing / Footwear / Both): Super Admin choice + filter, seeding by type, "Material" label
- [x] Daily report (methods, accounts, expected cash)
- [x] Udhaar outstanding report + WhatsApp reminder button
- [x] Profit report (gross profit, stock loss, cost-missing warning, groupings)
- [x] Voided bills and adjustments reports
- [x] Deploy (HTTPS, daily backups), demo store — live at https://stockpulse-pos.duckdns.org
- [x] Hardening: admin on secret path + lockout, API docs hidden in production
- [x] Payment sanity limits (max per payment, at most 10× the bill, no "1e9") + DB CHECK constraints
- [x] Security headers in nginx (CSP, Permissions-Policy), login limit 5/min + username lockout
- [x] Mobile login without 3D on weak devices, 40px touch targets, robots.txt
- [x] Deploy: build-then-restart update, optional Sentry, uptime monitor, off-server backup + restore test
- [x] Remove 3D completely (simple SVG login), 40px mobile controls, bad_quantity code
- [x] SEO 100 (robots.txt lets search engines see only the login page), no shirt picture on the dashboard (clothing + shoe stores)
- [x] A wrong SENTRY_DSN no longer crashes the backend (cleaned and checked at start)
- [x] Login text for any store (not only clothing); dashboard "Udhaar due" links 24px tall (accessibility 100)
- [x] Off-server backup on Google Drive keeps the last 30 days (BACKUP_REMOTE_KEEP_DAYS)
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
