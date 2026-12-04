# Coding Standards — StockPulse

## General
- English for code, comments, UI text and commit messages. Simple words.
- Small, focused changes. One feature per branch / pull request.
- Every feature comes with tests. Run tests before pushing.

## Backend (Django / DRF)
- Format and lint with **ruff** (line length 110). Imports sorted by ruff.
- Each app: `models.py`, `services.py`, `selectors.py`, `serializers.py`, `views.py`, `urls.py`, `tests/`.
- **Views are thin**: validate with a serializer → call a service → return serializer data.
- **Services** hold business logic, use keyword-only arguments, run in `transaction.atomic()`, and raise `BusinessError(message, code)`.
- **Selectors** hold read queries; use `select_related` / `prefetch_related` to avoid N+1 queries.
- Every tenant model inherits `TenantModel`. Every queryset is filtered by store. Client-sent IDs are checked against the user's store.
- Money: `Decimal` + `money()`. Never `float`. Never round in the frontend for saving.
- Stock: only `move_stock()`.
- Never hard-delete sales, returns, products or stock rows.
- Use `TextChoices` for status/type fields.
- Migrations: one per change, with clear names. Never edit a migration that is already deployed.
- Settings and secrets from env variables only.
- API errors always in `{code, message, fields}` shape.

### Tests
- `tests/test_services.py` for business rules, `tests/test_api.py` for endpoints, `tests/test_tenancy.py` for isolation.
- Must-have tests: totals and tax, discount limits, payments and change, stock after sale/return/void/transfer, idempotent sale, another store's data is hidden, role permissions.

## Frontend (React / TypeScript)
- TypeScript strict mode. No `any` unless explained.
- ESLint + Prettier.
- Feature folders: `features/pos`, `features/products`, `features/stock`, ... each with `pages/`, `components/`, `api.ts`, `types.ts`.
- Server data with TanStack Query; local UI state with React state / small stores. Cart state stays on the POS page.
- One API client (`lib/api.ts`) that adds JWT, `X-Branch-Id`, refreshes tokens and maps errors.
- Show money with one helper `formatMoney()`; keep money as strings from the API.
- POS screen must work with keyboard only and be fast on a low-end PC.
- Tailwind for styling; shared components in `components/` (Button, Input, Modal, Table).

## Git
- Branches: `main` (stable), `dev`, feature branches `feature/<short-name>`.
- Commit messages: `feat: ...`, `fix: ...`, `docs: ...`, `refactor: ...`, `test: ...`.
- Never commit `.env`, databases, `node_modules`, build output.
