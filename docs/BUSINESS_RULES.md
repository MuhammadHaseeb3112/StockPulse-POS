# Business Rules — StockPulse

This file is the source of truth for **how the shop works** inside the software. Every service and screen must follow these rules. If code and this file disagree, ask the owner before changing either.

Target market (Phase 1): small-city clothing shops in Pakistan (e.g. Khanpur) that sell **stitched garments by piece** and **unstitched fabric by meter/yard**, often with **udhaar (credit)** for known customers.

---

## 1. Platform, stores, branches, users

- **Super Admin (platform owner)** creates every store manually in Phase 1. There is no public signup.
  - Creates: Store + first Branch + Owner user, with a temporary password.
  - Chooses the **store type**: `clothing` (default), `footwear` or `both` (clothing & footwear). Only Super Admin sets or changes it (Django admin); the store API returns it read-only. The store list can be filtered by type.
  - The type decides the default units and size sets (§3, §4) and the product form label for the `fabric` field: Clothing "Fabric", Footwear "Material", Both "Fabric / Material".
  - Changing the type later only **adds** the new type's missing default units/size sets. Existing units, size sets, products and bills never change.
  - Owner must change the password on first login (`must_change_password`).
  - Super Admin can deactivate a store (unpaid subscription). Inactive store users cannot log in.
- **Owner** creates managers and cashiers. **Manager** creates cashiers only, in their own branches.
- New staff get a **temporary password** (shown once) and must change it on first login. Owner/manager can reset a staff password the same way.
- Staff are never deleted: they are **turned off** (`is_active`), which logs them out at once. Changing or resetting a password also logs out the user's other sessions.
- Usernames are unique across the whole platform. Suggest the shop name in front, e.g. `faran.ali`.
- **Currency is always PKR.** It is never shown, asked or changed.
- A user can have **many allowed branches** (`UserBranch`). Owner always has all branches plus an "All branches" view in reports.
- Cashier normally has one branch. The header `X-Branch-Id` selects the working branch; the server checks it is allowed.

### Roles are a ladder

`owner` ⊃ `manager` ⊃ `cashier`. A higher role can do everything the lower role can, with the same login.

| Action | Cashier | Manager | Owner |
|---|---|---|---|
| Make bills, hold bills, returns, exchanges | ✅ | ✅ | ✅ |
| Manual discount within limit | ✅ | ✅ | ✅ |
| Discount above limit, void bill | ❌ | ✅ | ✅ |
| Give udhaar (credit) | Setting | ✅ | ✅ |
| Products, categories, size sets, units, colors | ❌ | ✅ | ✅ |
| Stock receive / adjust / transfer | ❌ | ✅ | ✅ |
| Promotions | ❌ | ✅ | ✅ |
| Create cashiers | ❌ | ✅ | ✅ |
| Create managers, store settings, branches, payment accounts | ❌ | ❌ | ✅ |
| See cost price | ❌ never | Setting | ✅ |
| Profit reports | ❌ | ❌ | ✅ |

## 2. Cost price visibility

- Store setting `managers_can_see_cost` (owner only), default **off**.
- Cashier: cost is **never** sent by the API, in any response.
- Manager with setting off: cost field is not shown and not sent; if a manager sends a cost value, the server **ignores** it.
- Manager with setting on: cost field is shown and **optional**.
- Owner: always sees and edits cost.
- Cost can be **empty (null)**. A product is never blocked because cost is missing.
- Owner has a **"Cost missing"** filter on the product list to fill costs later.
- Profit reports show a warning: "N items sold without cost — profit is incomplete".
- Each bill line saves the cost at sale time (`SaleItem.unit_cost`). If it was empty and the owner fills the cost later, profit reports use the **current variant cost** for those old lines and mark them **"estimated"**. Owner can also run "Apply current cost to past sales without cost" to save it permanently.
- Enforce in serializers (remove field by role/setting), not only in the UI.

## 3. Units

- Table `Unit` per store. A new clothing (or both) store gets **Piece (pc, whole numbers only)**, **Meter (m, decimals)**, **Yard / Gaz (yd, decimals)**. A new footwear store gets **Piece** only (shoes are always sold by piece/pair).
- Manager/owner can add units (e.g. "Dozen", "Than"), including from the product form ("+ New unit").
- `allow_decimal`: if false, quantities must be whole numbers everywhere (stock, bills, returns, adjustments).
- All quantities are stored as `DECIMAL(12,3)`.
- **Unit lock:** once a product has any stock movement or sale, its unit cannot change. Create a new product instead.
- Packed unstitched suits (2-piece / 3-piece) are **Piece** products. Loose fabric from a roll/than is **Meter** or **Yard**.

## 4. Categories, size sets, colors

- **Category** has an optional `default_unit` and `default_size_set`. Choosing a category in the product form pre-selects them; the user can change both.
- **SizeSet** (per store): name + ordered list of values. Seeded by store type:
  - Clothing: Shirt sizes (S, M, L, XL, XXL), Pant waist (28–40), Kids age (2-3Y … 12-13Y), Fabric width (Small, Medium, Large).
  - Footwear: Men shoes (UK) (6–11), Women shoes (UK) (3–8), Kids shoes (C8–C13, 1, 2), Shoes (EU) (36–46).
  - Both: all of the above.
  - Every store can add its own sets and type custom sizes (e.g. "7.5", "9 Wide").
- Sizes are chosen by **multi-select** from the set, and the user can type a custom size.
- For decimal units (meter/yard) the UI label "Size" becomes **"Width (Arz)"**. Same database field.
- **Colors** have no sets. A store `Color` list grows automatically; the form suggests existing colors and allows a new name. Names are matched case-insensitively ("black" = "Black").
- Variants store size and color as **plain text** (copied from the choice), so renaming a set never changes old products or bills.

## 5. Products and variants

- **Product** = one design/article (name, article no, category, brand, unit, base sale price, base cost).
- **ProductVariant** = one sellable size + color combination, with its own SKU, barcode, stock and optional price/cost override.
- **Every product has at least one variant.** A product with no size/color gets one default variant (size and color empty). Billing always sells variants.
- **No default sizes or colors are ever created by the system.** Only what the user selects and fills.

### Product form (matrix / grid)

1. Product details: name, article no (typed by user), category, unit, base price, base cost (if allowed).
2. Select sizes (multi-select) and colors.
3. Grid with tabs, rows = sizes, columns = colors:
   - **Quantity** tab: opening stock per cell. Empty cell = this combination is **not created**.
   - **Price** tab: pre-filled with the base price; change only cells that differ. Bulk buttons: set a whole row (size) or column (color).
   - **Cost** tab: same as price, only for users allowed to see cost.
4. Save creates 1 Product, N Variants (only filled cells), opening stock movements.
- Variant price/cost: `NULL` = use the product's base value. Changing the base later updates only variants without their own value.
- Sizes/colors can be added to an existing product later (new stock arrived).

### Identifiers

| Field | Made by | Editable | Example |
|---|---|---|---|
| id | system | no | 45 |
| article_no | user | yes | WW-101 |
| sku | system: `ARTICLE-SIZE-COLOR` | yes | WW-101-M-BLACK |
| barcode | system (12 digits) or factory barcode typed in | yes | 200000000032 |

Barcode and SKU are unique per store.

### Product list

- Row per product: article, name, category, unit, variant count, total stock (with unit), price range, actions.
- Expand to see variants: size, color, SKU, barcode, price, stock (current branch), actions: Edit, Adjust stock, Print labels.
- Filters: category, brand, low stock, **cost missing** (owner), inactive.
- Editing a product or variant never changes stock. Stock changes only through stock actions.

## 6. Stock

- `StockItem` = quantity per variant per branch. `StockMovement` = every change, forever.
- Only `inventory.services.move_stock()` changes stock.
- Movement types: `opening`, `purchase` (receive), `sale`, `return`, `void`, `transfer_out`, `transfer_in`, `adjustment`.
- **Adjust stock** (manager/owner) always needs a **reason** and an optional note:

| Reason | Use |
|---|---|
| `damaged` | Torn, stained, defective |
| `lost` | Lost / theft |
| `cut_piece_waste` | Last small piece of a roll that cannot be sold |
| `gift_personal` | Given away / taken for personal use |
| `count_correction` | Stock count difference (+ or −) |
| `found_extra` | Found more than recorded (+) |

- Each adjustment stores the **cost value** at that moment (qty × cost) for the "Stock loss" line in profit reports.
- A leftover piece can also be **sold at a lower price** (line discount / manager price override) instead of being written off.
- Negative stock is blocked unless the store setting `allow_negative_stock` is on.

## 7. Labels (barcode tags)

- Print screen lists chosen variants with a **Copies** column.
  - Piece units: copies default to **current stock**.
  - Decimal units (meter/yard): copies default to **1** (one tag per roll/than).
  - Every copies value is editable (0 = skip).
- Output: **A4 sheet** (many labels per page) or **label printer** (one by one, e.g. 38×25 mm). Store setting.
- Label shows: shop name, product name, article no, size (or width), color, barcode bars + number, price (`/m` or `/yd` for decimal units). SKU optional (setting). **Cost never.**
- Sizes: A4 sticker sheet = 24 labels (3 × 8, 63.5 × 33.9 mm); label printer = 38 × 25 mm, one label per page. Print at 100% scale.
- Barcode: Code 128 drawn in the browser (no extra library). Bar width is fixed (0.25 mm on the label printer, 0.375 mm on A4) so every bar lands on whole printer dots and scans on 203 dpi printers; very long factory codes shrink to fit.
- After **Receive stock**, the user can print labels for the received items straight away (copies = received pieces, 1 per roll for meter/yard).

## 8. Billing

- Scan barcode / search SKU / name. Decimal units ask for the quantity (e.g. 2.5 m).
- Price comes from the server: variant price → active promotion (best one) → manual discount.
- Manual discount: per line or whole bill. Cashier limit `cashier_max_discount_percent`; above it needs manager/owner.
- Hold / resume bills.
- Bill number per branch: `S-<BRANCH>-000001`.
- Bill output Phase 1: print on any normal printer (A4/A5 template) and **share on WhatsApp** (PDF / link). Thermal 80/58 mm templates in Phase 2.

### Payments

- Methods: `cash`, `bank`, `jazzcash`, `easypaisa`, `card` (when a card machine exists). No payment gateway: the system only **records** how money was taken.
- Non-cash payments record **which store account** (`PaymentAccount`, set by owner, e.g. "Meezan – Owner", "JazzCash 0300…") and a reference (TID / last digits). Optional slip photo.
- Split payments are allowed.
- **Overpayment:** if total received > bill total, the difference is **change given back in cash**, whatever method was overpaid. Cashier confirms: "Return Rs 300 cash to customer?". Example: bill 3,700, JazzCash 4,000 → change 300 cash.
- **Payment limits** (catch typing mistakes): one payment line at most Rs 1 crore (`MAX_PAYMENT_AMOUNT`); a bill may take at most 10 × its total, but bill total + Rs 100,000 is always allowed (e.g. a big note for a small bill). Amounts must be plain numbers (`1500` or `1500.50`).
- Cash drawer expected = cash payments − change given − cash refunds − cash expenses.

### Udhaar (credit / khata)

- A bill can be **partly or fully unpaid** (customer may pay 0 and take everything on udhaar). Then a **customer (name + phone) is required** and a **due date** must be set.
- `Sale.paid_total`, `Sale.balance_due`, `Sale.payment_status` = `paid` / `partial` / `unpaid`.
- Each customer has a **khata (ledger)**. Every change is a ledger row: bill on credit (+), payment (−), return credit (−), manual correction (±).
- Optional `credit_limit` per customer. Over the limit needs manager/owner.
- Store setting `cashiers_can_give_credit` (default on).

**Receiving a later payment ("vasooli"):**
1. Customers → customer → **Receive payment**: amount, method, account, reference, optional slip photo.
2. The payment is applied to the **oldest unpaid bill first** (default) or to a bill the user picks.
3. Each bill's `paid_total`, `balance_due` and status update. Payment history is shown on the bill.
4. Customer balance updates.

**Reports (accrual rule):**
- A sale counts as **sale and profit on the day the bill is made**, even if unpaid. Udhaar is money **owed to the shop**, not a lost sale.
- Money received later is **"Udhaar recovered"** (cash-in), **not a new sale**.
- Daily report shows: Sales, Received at billing, New udhaar, Udhaar recovered, Total money in, per method/account.
- "Udhaar outstanding" report: per customer, per bill, due date, overdue days.

**Reminders:**
- Phase 1: dashboard list **Due today / Overdue**, and a **"Send WhatsApp reminder"** button that opens WhatsApp with a ready message (bill no, date, total, paid, balance, due date, store accounts). Free, no API.
- Phase 2: automatic reminders on and after the due date via WhatsApp Business API, SMS or email (Celery background job, runs daily).

## 9. Returns and exchanges

- A bill is **never edited or deleted**. A return is a **separate document** linked to the bill.
- Find the bill by number. For each line choose a return quantity ≤ `quantity − returned_quantity`.
- Within `return_days_limit`; manager/owner can override.
- Refund amount = what the customer actually paid per unit for that line (after promotions/discounts).
- Condition per line: **Back to stock** (`return` movement) or **Damaged** (no restock; recorded as damaged loss).
- Refund method: cash, original method/account, **store credit voucher**, or **reduce udhaar** (for credit bills, the refund first reduces `balance_due`).
- Reports: Sales − Returns = **Net sales**. Profit drops by the profit of the returned items.
- Exchange = return + new sale in one step; only the difference is paid or refunded. The return's value is a payment of type "exchange" on the new bill; a bill made by exchange cannot be voided (use a return).
- Store credit voucher: code like `V7KQ3M2X`, spent at the till as a payment. It is never paid out as cash change; voiding a bill paid by voucher puts the money back on the voucher.
- A return can be made in any branch of the store; returned stock goes to the branch where it is returned.

## 10. Void

- For a bill made **by mistake** (wrong items, duplicate, customer refused at the counter).
- **Same day only, whole bill only, manager/owner only, reason required.**
- Bill stays in the list marked **VOIDED**; not counted in sales; stock comes back (`void` movement); payments are reversed in the drawer report.
- Not allowed if the bill has returns or udhaar payments received later (use a return instead).
- "Voided bills" report for the owner (who, when, why).

## 11. Promotions (sales)

- **Promotion:** name, type (`percent`, `amount_off`, `fixed_price`), value, start and end date-time, branches (all or selected), active flag.
- **PromotionTarget rows** say what it applies to. A row can set any of: category, brand, product, variant, size, color. A variant matches a row when **all filled fields match**. Examples:
  - category = Shirts → all shirts
  - product = WW-101 → every size and color of WW-101
  - product = WW-101 + color = Orange → only orange WW-101
  - variant = WW-101-L-BLACK → one variant
  - A category also covers its sub-categories (Men → Men > Shirts). Size and color ignore upper/lower case.
- At billing the server finds active promotions for the variant. If several match, **the one giving the lowest price wins** (same price: the older one). Promotions do **not stack**. A fixed price above the item's own price does nothing.
- Manual discount on top of a promotion: store setting `allow_manual_discount_on_promo` (default off).
- The bill line stores list price, promotion used, promotion discount, manual discount, final line total.
- Profit is always calculated from the **final price actually paid**. Reports show sales and discount per promotion.
- No need to reprint tags; the price changes in the system for the promotion dates.

## 12. Profit report (owner only)

```
Net sales                (sales − returns)
− Cost of goods sold     (cost of items sold − cost of returned items)
= Gross profit
− Stock loss             (adjustments: damaged, lost, waste, gift — at cost)
− Expenses               (Phase 2)
= Net profit
⚠ N items without cost   (profit incomplete)
```

- Tax collected is taken out of net sales before profit (it is not the shop's money).
- Bill lines without a cost price are **left out of profit** (their sales are shown apart with the warning), so profit is never made larger by a missing cost.
- Returned items take their cost back out of cost of goods sold. A **damaged** return also adds its cost to stock loss.
- Count corrections and "found extra" are shown apart (at cost), not in the loss line.
- Sales count on the bill date; returns and adjustments on their own date.

Group by: day/month, branch, category, brand, product, cashier, promotion.

## 13. Money rules

- All money is `DECIMAL(12,2)`, rounded with `money()`. Quantities `DECIMAL(12,3)`.
- Totals are calculated only on the server.
- Every sale has a client `uuid`; the same uuid twice returns the first sale.
