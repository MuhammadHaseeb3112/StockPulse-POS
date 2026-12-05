# Features — StockPulse

**P1** = MVP (average, sellable to the first shops), **P2** = second release, **P3** = SaaS and growth, **P4** = later. Detailed rules: `docs/BUSINESS_RULES.md`.

## 1. Platform and accounts
- Super Admin creates store + first branch + owner (temporary password) — P1
- Owner must change password on first login — P1
- Store active/inactive (subscription control) — P1
- Roles as a ladder: owner ⊃ manager ⊃ cashier, one login — P1
- Users with several allowed branches; owner "All branches" view — P1
- Owner creates managers/cashiers, manager creates cashiers — P1
- Store settings (tax, discount limit, cost visibility, credit, return days, receipt text, labels) — P1
- Store payment accounts (bank, JazzCash, EasyPaisa) — P1
- Cashier quick PIN login on a shared till — P2
- Subscription plans, online renewal, public signup with trial — P3
- Super Admin panel (beyond Django admin) — P3

## 2. Products
- Store type (Clothing / Footwear / Both) set by Super Admin: seeded units and size sets, "Fabric"/"Material" label — P1
- Units: Piece, Meter, Yard seeded (footwear: Piece only); add own units; decimals per unit; unit lock — P1
- Categories with default unit and default size set — P1
- Size sets (shirt, pant waist, kids age, fabric width), multi-select + custom size — P1
- Colors list with suggestions — P1
- Product form with size × color grid: Quantity, Price, Cost tabs; row/column bulk set — P1
- Variant price/cost override — P1
- Article no (user), SKU and barcode (auto, editable, or factory barcode) — P1
- Product list with expandable variants, filters (low stock, cost missing) — P1
- Cost visibility by role and setting; cost optional — P1
- Barcode labels: copies default to stock, editable; A4 sheet or label printer — P1
- Product images, Excel import/export, bulk price change — P2

## 3. Stock
- Opening stock, receive stock — P1
- Stock adjustment with reasons (damaged, lost, cut-piece waste, gift, count correction, found extra) — P1
- Full stock history per variant — P1
- Low stock list — P1
- Transfer between branches — P1
- Stock valuation report — P2
- Transfer with sent/received steps — P3

## 4. Billing
- Scan / search, decimal qty for meter/yard — P1
- Automatic promotion price — P1
- Manual line / bill discount with cashier limit — P1
- Payments: cash, bank, JazzCash, EasyPaisa (+ account and reference), split — P1
- Overpayment → change in cash (any method) — P1
- **Udhaar:** partial/unpaid bill with customer and due date — P1
- Hold / resume bills — P1
- Bill print on normal printer (A4/A5) and WhatsApp share — P1
- Void (same day, manager/owner, reason) — P1
- Thermal receipt 80/58 mm, cash drawer — P2
- Card machine as a method — P2
- Offline billing with sync — P2
- Salesman on bill and commission — P2
- Urdu receipt — P2

## 5. Customers and udhaar (khata)
- Customer list (name, phone), purchase history — P1
- Khata ledger per customer, credit limit — P1
- Receive payment (vasooli), applied to oldest bill or chosen bill, slip photo — P1
- Due today / overdue list, WhatsApp reminder button — P1
- Automatic WhatsApp / SMS / email reminders — P2
- Loyalty points — P2

## 6. Returns and exchange
- Return by bill number, partial or full, within return days — P1
- Line condition: back to stock / damaged — P1
- Refund: cash, account, voucher, or reduce udhaar — P1
- Exchange in one step — P1
- Store credit voucher — P1

## 7. Promotions
- Promotion: %, Rs off, fixed price; dates; branches — P1
- Targets: category, brand, product, variant, size, color — P1
- Best promotion wins, no stacking — P1
- Buy X get Y, coupons, bundles — P2

## 8. Reports
- Dashboard: today sales, bills, returns, udhaar given, udhaar recovered — P1
- Daily report by payment method and account, expected cash in drawer — P1
- Udhaar outstanding report — P1
- Profit report (owner): gross profit, stock loss, cost-missing warning; by day, branch, category, product, promotion — P1
- Voided bills and stock adjustments reports — P1
- Item-wise / size-color-wise sales, best & slow sellers, branch comparison — P2
- Excel / PDF export — P2

## 9. Other
- Expenses and cash book — P2
- Shifts with cash counting — P2
- Suppliers and purchase orders — P2
- Audit log — P2
- FBR POS integration — P3
- Owner mobile app, online store sync — P4
