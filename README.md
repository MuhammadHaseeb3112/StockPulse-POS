# StockPulse

Point of sale (POS) and store management software for clothing and garment stores. Sold to store owners, from a single shop to multi-branch chains, as a subscription (SaaS) product. Built for Pakistan first, starting with small-city shops that sell stitched garments by piece and unstitched fabric by meter or yard.

## What it does

- Fast billing: barcode scan, hold/resume bills, split payments (cash, bank, JazzCash, EasyPaisa, store credit), change in cash
- Udhaar (credit) khata: partial payments, due dates, later payments, WhatsApp reminders
- Units: piece, meter, yard (and custom), with decimal quantities for fabric
- Products with size × color grid, per-variant prices, auto SKU/barcode, label printing (A4 sheet or label printer)
- Promotions (Eid / season sales) on categories, products, sizes or colors
- Stock per branch, stock history, transfers between branches, low-stock alerts, stock counts
- Returns, exchanges and store credit vouchers, which clothing stores handle every day
- Discounts and season sales, with discount limits per role
- Customers and loyalty points
- Purchases, suppliers, expenses and a daily cash book
- Staff roles, cashier shifts with cash counting, salesman commission
- Reports and an owner dashboard
- Multi-branch and multi-store (multi-tenant) SaaS
- Offline billing that syncs when the internet returns
- Pakistan-ready: PKR, GST/sales tax, optional FBR POS integration, Urdu/English receipts

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS, Django REST Framework |
| Database | PostgreSQL 16 (also for local work and tests) |
| Cache / queue | Redis, Celery, Celery Beat |
| Auth | JWT (SimpleJWT, rotating refresh tokens), role-based permissions |
| API docs | drf-spectacular (OpenAPI / Swagger) |
| Frontend | React 18, Vite, TypeScript, Tailwind CSS 4, Radix UI, TanStack Query, React Router 7 |
| 3D (login only) | react-three-fiber + drei, lazy-loaded |
| Offline | PWA: service worker + IndexedDB |
| Printing | 80mm / 58mm thermal receipts, Code128 barcode labels |
| Deployment | Docker Compose, Nginx, Gunicorn |

## Project documents

| File | Contents |
|---|---|
| `README.md` | This overview |
| `CLAUDE.md` | Rules for Claude: stack, commands, structure, conventions |
| `docs/BUSINESS_RULES.md` | How the shop works: roles, cost, units, products, stock, billing, udhaar, returns, void, promotions, profit |
| `docs/UI_DESIGN.md` | Look and feel: clothing theme, colors, responsive layout, 3D rules, key screens |
| `docs/ARCHITECTURE.md` | System design, apps, multi-tenancy, key flows, offline, printing, security |
| `docs/DATABASE.md` | Tables, fields and relations |
| `docs/API.md` | API endpoints and request/response rules |
| `docs/FEATURES.md` | Full feature list by module |
| `docs/ROADMAP.md` | Phases from MVP to full product, with progress checkboxes |
| `docs/DEPLOYMENT.md` | Server setup, HTTPS, backups, updates, moving servers, demo server |
| `docs/CODING_STANDARDS.md` | How code is written in this project |
| `docs/BUSINESS_PLAN.md` | Pricing plans and how to sell |

## Folder structure

Apps marked *(later)* are created in their roadmap phase.

```
StockPulse/
├── CLAUDE.md
├── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml
├── .github/workflows/ci.yml   # lint + tests + build on every push
├── .claude/settings.json
├── docs/
├── backend/
│   ├── manage.py
│   ├── requirements.txt, requirements-dev.txt, pyproject.toml (ruff)
│   ├── Dockerfile, docker-entrypoint.sh
│   ├── config/                # settings, urls, wsgi, celery
│   └── apps/
│       ├── core/              # base models, money helpers, permissions, tenancy, errors
│       ├── accounts/          # users, roles, branches, login, store creation by Super Admin
│       ├── tenants/           # stores, branches, settings, payment accounts, document numbers
│       ├── catalog/           # units, size sets, colors, categories, brands, products, variants, labels
│       ├── inventory/         # stock, movements, receive, adjust, transfer
│       ├── sales/             # bills, pricing, payments, held bills, void
│       ├── returns/           # returns, exchanges, store credit vouchers
│       ├── customers/         # customers, udhaar khata, later payments (vasooli); loyalty later
│       ├── promotions/        # promotions and price resolver
│       ├── purchases/         # (later) suppliers, purchase orders, goods received
│       ├── expenses/          # (later) expenses, cash book
│       ├── shifts/            # (later) cashier shifts, cash drawer
│       ├── reports/           # dashboard, daily, udhaar, profit, voided, adjustments reports
│       └── integrations/      # (later) FBR, SMS, WhatsApp
└── frontend/
    ├── Dockerfile, nginx.conf
    └── src/
        ├── App.tsx            # routes
        ├── main.tsx           # providers
        ├── styles/index.css   # design tokens (Tailwind @theme)
        ├── features/          # one folder per module (auth, dashboard, pos, products, ...)
        ├── components/        # ui/ (base components), layout/ (sidebar, top bar, bottom nav), icons/
        └── lib/               # api client, session, money format, effects, theme
```

## Local setup

Needs Python 3.12+, Node 22+ and PostgreSQL 16 (installed locally or in Docker). Redis is optional for daily work.
StockPulse runs on PostgreSQL only — there is no SQLite fallback, so local runs and tests match production.

One-time database setup (in `psql` as the `postgres` user; the test runner needs CREATEDB):

```sql
CREATE USER stockpulse WITH PASSWORD 'stockpulse' CREATEDB;
CREATE DATABASE stockpulse OWNER stockpulse;
```

```bash
cp .env.example .env              # then set SECRET_KEY and DATABASE_URL (and POSTGRES_PASSWORD for Docker)

# backend (terminal 1)
cd backend
python -m venv .venv && .venv\Scripts\activate      # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py createsuperuser                     # Super Admin
python manage.py runserver                           # http://localhost:8000
python manage.py seed_demo --owner <username>        # optional: demo data in an existing store (--reset removes it)

# frontend (terminal 2)
cd frontend
npm install
npm run dev                                          # http://localhost:5173 (calls /api through the Vite proxy)
```

- App: http://localhost:5173 (UI kit for development: http://localhost:5173/ui-kit)
- API docs: http://localhost:8000/api/docs/ (only with `DEBUG=True`; production: 404 unless logged in to the admin)
- Django admin (Super Admin): http://localhost:8000/admin/ (path from `ADMIN_URL`; production uses a secret path)
- Health: http://localhost:8000/api/health/

Full stack in Docker (nginx + Django/Gunicorn + PostgreSQL 16 + Redis):

```bash
docker compose up -d --build                         # migrations run automatically
docker compose exec backend python manage.py createsuperuser
```

Open http://localhost:8080 (API docs: http://localhost:8080/api/docs/).

Checks before pushing (the same as CI):

```bash
cd backend  && ruff check . && ruff format --check . && python manage.py test
cd frontend && npm run lint && npm run format:check && npm run test && npm run build
```
