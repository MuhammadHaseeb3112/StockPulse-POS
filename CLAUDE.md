# CLAUDE.md — StockPulse

Read this first in every session. Then read `docs/BUSINESS_RULES.md` (how the shop works) and the doc that matches the task in `docs/`.

## What this project is

StockPulse is a commercial POS and store management SaaS for clothing stores (single shops to multi-branch chains), Pakistan first. Phase 1 targets small-city shops (e.g. Khanpur) selling stitched garments by piece and unstitched fabric by meter/yard, often on udhaar (credit). Owner: Shahzaib. It is a long-term product that will be sold, so correctness of money and stock matters more than speed.

## Communication

- Talk to the owner in **Roman Urdu**.
- Write all code, comments, commit messages, UI text, API messages and docs in **simple English**.
- Before a big change, say in a few lines what you understood and what you will do.

## Tech stack

- Backend: Python 3.12, Django 5, DRF, SimpleJWT, django-filter, drf-spectacular, Celery + Redis
- Database: PostgreSQL 16 (SQLite only for quick local runs/tests)
- Frontend: React 18 + Vite + TypeScript, Tailwind CSS, Radix UI, TanStack Query, React Router, Framer Motion, react-three-fiber (lazy, only outside work screens)
- Deployment: Docker Compose, Nginx, Gunicorn
- No mobile app for now.

## Commands

```bash
# backend (from backend/)
python manage.py runserver
python manage.py makemigrations && python manage.py migrate
python manage.py test                      # all tests
python manage.py test apps.sales           # one app
ruff check . && ruff format .              # lint + format

# frontend (from frontend/)
npm run dev
npm run build
npm run lint
npm run test

# docker (from project root)
docker compose up -d --build
docker compose exec backend python manage.py migrate
```

## Folder structure

- `backend/config/` settings, urls, celery
- `backend/apps/<app>/` one Django app per module: `models.py`, `services.py`, `selectors.py`, `serializers.py`, `views.py`, `urls.py`, `permissions.py`, `tasks.py`, `tests/`
- `frontend/src/features/<module>/` pages, components and hooks of one module
- `docs/` architecture, database, API, features, roadmap, standards

## Golden rules (never break these)

1. **Every business table has `store` (tenant).** Every query filters by `request.user.store_id`. Never return another store's data. Use `StoreScopedMixin` and `get_branch()`.
2. **Money is `Decimal`, never float.** Use `apps.core.money.money()` to round to 2 places. Quantities are `Decimal(12,3)` (meters/yards); respect the unit's `allow_decimal`. API sends money and quantities as strings.
3. **Stock changes only through `inventory.services.move_stock()`.** It writes a `StockMovement` row every time. Never edit `StockItem.quantity` directly.
4. **Prices, discounts and tax are calculated on the server.** Never trust totals from the frontend.
5. **Business logic lives in `services.py`**, wrapped in `transaction.atomic()`. Views stay thin.
6. **Sales are idempotent.** The till sends a `uuid`; the same uuid twice returns the first sale.
7. **Sales and receipts store a snapshot** (product name, size, color, price) so old bills never change.
8. **Nothing is hard-deleted** for products, sales, returns or stock. Use `is_active` or a status.
9. **Branch comes from the `X-Branch-Id` header** (or the user's default branch) and must be in the user's allowed branches.
10. **Secrets only in `.env`.** Never commit `.env` or real keys.
11. **Cost price is hidden in serializers** from cashiers always, and from managers unless `managers_can_see_cost` is on. Cost may be null.
12. **Bills are never edited or deleted.** Returns, voids and udhaar payments are separate records linked to the bill.
13. **Reports are accrual:** a sale counts on the bill date even if unpaid; udhaar recovered is money-in, not a new sale.

## Roles

`owner` ⊃ `manager` ⊃ `cashier` (a higher role can do everything a lower role can). Full table in `docs/BUSINESS_RULES.md`. Use permission classes in `apps.core.permissions` (`IsStoreMember`, `IsManager`, `IsOwner`, `ReadAnyWriteManager`).

## Errors

Services raise `BusinessError(message, code)`. The API always returns `{"code", "message", "fields"}`.

## UI

Follow `docs/UI_DESIGN.md`: clothing theme (ink / thread / linen), fully responsive (phone, tablet, desktop), unique and attractive, 3D only on login, dashboard header, empty states and the marketing site. Billing and other work screens stay fast, keyboard-friendly and free of 3D.

## Working rules for Claude

- Work on the current phase in `docs/ROADMAP.md`. Tick the box when a task is done and tested.
- Write tests for every service and endpoint you add (money, stock and tenant isolation tests are a must).
- Run the tests before saying a task is done.
- Make only the changes asked for. Do not rename or restructure other code without asking.
- If you change a model, the database design or an API, update `docs/DATABASE.md`, `docs/API.md` or `docs/ARCHITECTURE.md` in the same task.
- Keep the owner's PC light: do not run heavy builds or many parallel processes on it.
