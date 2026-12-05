# UI Design — StockPulse

Goal: a POS that feels made **for clothing shops** — unique, attractive and modern — while staying **fast and simple** for a cashier on a low-end PC and for an owner on a phone.

## 1. Principles

1. **Speed first on work screens.** Billing, returns and stock screens must open fast and work with keyboard and scanner only. Beauty never slows these screens.
2. **Wow on the edges.** Login, dashboard header, empty states, onboarding and the marketing site carry the strong visual identity and 3D.
3. **Fully responsive.** Every screen works on phone (360 px), tablet (768 px) and desktop (1280 px+). Billing is designed for desktop/tablet first; owner screens (dashboard, reports, udhaar) for phone first.
4. **Simple words, big targets.** Simple English labels, touch targets ≥ 44 px, clear numbers (prices large and bold).
5. **One look everywhere.** All colors, spacing and fonts come from design tokens, not one-off values.

## 2. Clothing theme

**Mood:** a modern tailor's studio — fabric, thread, measuring tape, hangers.

| Token | Color | Use |
|---|---|---|
| `ink` | #1F2340 (deep indigo, like denim) | Sidebar, headings, primary buttons |
| `thread` | #C8963E (gold thread) | Accents, active states, highlights (on dark or as a background) |
| `thread-dark` | #8A6224 | Gold **text** on light backgrounds (AA contrast) |
| `linen` | #F6F1E9 (off-white fabric) | App background (light mode) |
| `chalk` | #FFFFFF | Cards |
| `maroon` | #8E2A3B | Danger, void, udhaar overdue |
| `fern` | #2F7D5B | Success, paid, stock in |
| `slate` | #5B6274 | Secondary text |
| Dark mode | ink background, linen text, thread accents | Optional toggle |

Final values are checked for contrast (WCAG AA) before use.

**Motifs (subtle, never noisy):**
- Very light fabric-weave texture on the background and login.
- Measuring-tape style dashed dividers and progress bars.
- Hanger, needle, tape, roll icons for empty states and category placeholders.
- Stitch-line (dashed) borders on dropzones and "add" cards.

**Typography:** a clean geometric sans (e.g. Manrope or Inter) for UI; tabular numbers for prices and quantities. Urdu font (Noto Nastaliq Urdu) for Urdu receipts in Phase 2.

## 3. 3D usage

3D is used to make the product feel premium, **only where it does not slow work**.

| Place | 3D idea |
|---|---|
| Login / first-login password screen | Slowly rotating fabric roll or mannequin with a shirt, soft lighting |
| Dashboard header (owner) | Small animated 3D garment or rotating hanger; numbers float beside it |
| Empty states (no products, no udhaar) | Small 3D hanger / folded clothes |
| Marketing website (Phase 3) | Hero scene: clothes on a rack, fabric unrolling |

Rules:
- Library: `@react-three/fiber` + `@react-three/drei`, **lazy-loaded** (separate chunk) so billing never downloads it.
- Models as compressed GLB (Draco/meshopt), under ~1–2 MB each, low poly with baked lighting. Models can be made in Blender by the owner.
- Show a static image fallback on weak devices, when WebGL is missing, or when the user turns on **"Reduce effects"** (setting, also respects `prefers-reduced-motion`).
- **No 3D on**: billing, returns, stock, product grid, labels, reports tables.
- Light motion elsewhere: small hover lifts, smooth page transitions (CSS on work screens; Framer Motion only on the dashboard/marketing), never longer than ~250 ms.

## 4. Screen layout

- **Desktop:** left sidebar (ink) with icons + labels, top bar with branch switcher, search and user menu.
- **Tablet:** collapsible sidebar.
- **Phone:** bottom navigation (Dashboard, Sales, Udhaar, Products, More).

### Billing screen (most important)
- Left: big scan/search box (always focused), cart lines with large qty and price, promotion badge on discounted lines.
- Right: total in very large numbers, discount, payment buttons (Cash, JazzCash, EasyPaisa, Bank, Udhaar), received amount, change.
- Keyboard: F2 search, F4 customer, F8 pay, F9 hold, Esc clear, Enter confirm.
- Meter/yard items open a small number pad for the quantity (2.5 m).
- Colors: change in fern, udhaar balance in maroon.

### Product create grid
- Sizes as rows, colors as columns, tabs Quantity / Price / Cost.
- Tab/Enter moves cell to cell; changed price cells highlighted in thread gold.
- On phone the grid becomes a list of size+color cards.

### Dashboard (owner)
- Cards: Today sales, Bills, Returns, Udhaar given, Udhaar recovered, Market udhaar, Low stock.
- Simple charts (sales last 7/30 days, top categories).
- Due today / overdue udhaar list with WhatsApp buttons.

## 5. Components and libraries

- React + TypeScript + Tailwind CSS 4. Tokens live in `frontend/src/styles/index.css` (`@theme`), so classes like `bg-ink`, `text-thread-dark`, `bg-linen` work everywhere. Semantic tokens `bg`, `surface`, `surface-2`, `text`, `muted`, `line`, `accent-text` switch automatically in dark mode — use them for page and card colors.
- Radix UI primitives for accessible dialogs, menus, tabs.
- Icons: Lucide + custom clothing icons (`components/icons/ClothingIcons.tsx`: hanger, fabric roll, measuring tape, needle, shirt).
- Charts: small CSS/SVG charts in `features/reports/components/BarChart.tsx` (no chart library, light on low-end PCs). Add Recharts only if a report needs more.
- Animations: CSS keyframes (`animate-fade-in`, `animate-rise-in`), Framer Motion (small, non-work screens), 3D: react-three-fiber (lazy).
- Shared components (`components/ui`): Button, Input, MoneyInput, QtyInput, Card, StatCard, Badge (Paid / Partial / Unpaid / Voided / Promo), Modal (bottom sheet on phone), Tabs, Table, EmptyState, Spinner. Select, Textarea, Switch, ChipGroup (multi-select chips) and `toast()` are in `components/ui` too. Still to add when needed: Drawer.
- Development page `/ui-kit` shows every base component (hidden in production builds).

## 6. Quality checks for every screen

- Works at 360, 768, 1280 px widths.
- Usable with keyboard only (billing must be).
- Loading, empty and error states designed.
- Lighthouse performance ≥ 90 on the billing page (no 3D, no heavy images).
- Text contrast AA.
