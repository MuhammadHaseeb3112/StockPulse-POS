"""
Bill calculation (docs/BUSINESS_RULES.md §8). Totals are worked out only on the server.

Order per line: list price × qty → promotion → manual discount (line + share of bill discount) → tax.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from django.utils import timezone

from apps.core.exceptions import BusinessError
from apps.core.money import ZERO, money, qty
from apps.promotions.selectors import PromotionFinder

HUNDRED = Decimal("100")


@dataclass
class PricedLine:
    variant: object
    quantity: Decimal
    list_price: Decimal
    gross: Decimal
    promotion: object = None
    promotion_name: str = ""
    promotion_discount: Decimal = ZERO
    line_discount: Decimal = ZERO
    bill_share: Decimal = ZERO
    tax_amount: Decimal = ZERO
    line_total: Decimal = ZERO

    @property
    def manual_discount(self) -> Decimal:
        return self.line_discount + self.bill_share

    @property
    def net_before_bill(self) -> Decimal:
        return self.gross - self.promotion_discount - self.line_discount


@dataclass
class PricedBill:
    lines: list[PricedLine] = field(default_factory=list)
    subtotal: Decimal = ZERO
    promotion_discount: Decimal = ZERO
    manual_discount: Decimal = ZERO
    discount_total: Decimal = ZERO
    tax_total: Decimal = ZERO
    total: Decimal = ZERO

    @property
    def manual_percent(self) -> Decimal:
        """Manual discount as % of the price after promotions (for the cashier limit)."""
        base = self.subtotal - self.promotion_discount
        return (self.manual_discount * HUNDRED / base) if base > 0 else ZERO


def _check_variant(variant, store_id):
    if variant.store_id != store_id:
        raise BusinessError("Item not found.", "variant_not_found")
    if not (variant.is_active and variant.product.is_active):
        raise BusinessError(f"{variant.sku} is turned off and cannot be sold.", "inactive_item")


def price_bill(*, store, branch, items, bill_discount="0", at=None) -> PricedBill:
    """items: [{"variant": ProductVariant, "quantity": "2.5", "manual_discount": "0"}]."""
    if not items:
        raise BusinessError("Add at least one item.", "empty_bill")
    bill = PricedBill()
    promotions = PromotionFinder(store, branch, at or timezone.now())
    for item in items:
        variant = item["variant"]
        _check_variant(variant, store.id)
        unit = variant.product.unit
        quantity = qty(item["quantity"], allow_decimal=unit.allow_decimal)
        if quantity <= 0:
            raise BusinessError("Quantity must be more than zero.", "bad_quantity")
        list_price = money(variant.effective_price)
        line = PricedLine(
            variant=variant, quantity=quantity, list_price=list_price, gross=money(list_price * quantity)
        )
        promo = promotions.best(variant, list_price)
        if promo:
            line.promotion = promo.promotion
            line.promotion_name = promo.promotion.name
            line.promotion_discount = min(money(promo.discount * quantity), line.gross)
        discount = money(item.get("manual_discount") or "0")
        if discount < 0:
            raise BusinessError("Discount cannot be negative.", "bad_discount")
        if discount > 0 and line.promotion_discount > 0 and not store.allow_manual_discount_on_promo:
            raise BusinessError(
                f"{variant.sku} is already on sale; extra discount is not allowed.", "discount_on_promotion"
            )
        if discount > line.gross - line.promotion_discount:
            raise BusinessError(f"Discount on {variant.sku} is more than its price.", "bad_discount")
        line.line_discount = discount
        bill.lines.append(line)

    _spread_bill_discount(bill.lines, money(bill_discount or "0"), store)

    rate = Decimal(store.tax_rate or 0)
    for line in bill.lines:
        net = line.net_before_bill - line.bill_share
        if rate > 0:
            if store.prices_include_tax:
                line.tax_amount = money(net * rate / (HUNDRED + rate))
                line.line_total = net
            else:
                line.tax_amount = money(net * rate / HUNDRED)
                line.line_total = net + line.tax_amount
        else:
            line.line_total = net
        bill.subtotal += line.gross
        bill.promotion_discount += line.promotion_discount
        bill.manual_discount += line.manual_discount
        bill.tax_total += line.tax_amount
        bill.total += line.line_total
    bill.discount_total = bill.promotion_discount + bill.manual_discount
    return bill


def _spread_bill_discount(lines, discount, store):
    """Share a whole-bill discount over the lines by value, so returns refund the right amount."""
    if discount < 0:
        raise BusinessError("Discount cannot be negative.", "bad_discount")
    if discount == 0:
        return
    base = sum((line.net_before_bill for line in lines), ZERO)
    if discount > base:
        raise BusinessError("Bill discount is more than the bill.", "bad_discount")
    eligible = [
        line
        for line in lines
        if line.net_before_bill > 0 and (store.allow_manual_discount_on_promo or not line.promotion_discount)
    ]
    eligible_base = sum((line.net_before_bill for line in eligible), ZERO)
    if not eligible or discount > eligible_base:
        raise BusinessError("Items on sale cannot get an extra discount.", "discount_on_promotion")
    left = discount
    for i, line in enumerate(eligible):
        share = (
            left
            if i == len(eligible) - 1
            else min(money(discount * line.net_before_bill / eligible_base), left)
        )
        line.bill_share = share
        left -= share
