"""
Promotion price resolver (docs/ARCHITECTURE.md "Price resolver").

Billing asks: which running promotion gives this variant the lowest price in this branch right now?
`PromotionFinder` loads the running promotions of a store once, so a bill with many lines needs few queries.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Category, ProductVariant
from apps.core.money import ZERO, money

from .models import Promotion, PromoType

HUNDRED = Decimal("100")


@dataclass(frozen=True)
class PromoPrice:
    promotion: Promotion
    discount: Decimal  # per unit
    price: Decimal  # per unit, after the promotion


def unit_discount(promotion, list_price: Decimal) -> Decimal:
    """Discount per unit this promotion gives on a list price (never below zero, never above the price)."""
    list_price = money(list_price)
    value = Decimal(promotion.value)
    if promotion.promo_type == PromoType.PERCENT:
        discount = money(list_price * value / HUNDRED)
    elif promotion.promo_type == PromoType.AMOUNT_OFF:
        discount = money(value)
    elif promotion.promo_type == PromoType.FIXED_PRICE:
        discount = list_price - money(value)
    else:
        discount = ZERO
    return min(max(discount, ZERO), list_price)


def running_promotions(store, branch=None, at=None):
    """Promotions that are on, inside their dates and valid in this branch (or all branches)."""
    at = at or timezone.now()
    branch_rule = Q(all_branches=True)
    if branch is not None:
        branch_rule |= Q(branch_links__branch=branch)
    return (
        Promotion.objects.for_store(store)
        .filter(is_active=True, starts_at__lte=at, ends_at__gt=at)
        .filter(branch_rule)
        .distinct()
        .order_by("id")
        .prefetch_related("targets")
    )


def category_tree(store) -> dict[int, int | None]:
    """{category_id: parent_id} of one store."""
    return dict(Category.objects.for_store(store).values_list("id", "parent_id"))


def category_line(category_id, tree) -> set[int]:
    """The category and all its parents (a target on "Men" also matches "Men > Shirts")."""
    found: set[int] = set()
    while category_id is not None and category_id not in found:
        found.add(category_id)
        category_id = tree.get(category_id)
    return found


def category_with_children(category_id, tree) -> set[int]:
    """The category and all categories under it."""
    children: dict[int, list[int]] = {}
    for cid, parent in tree.items():
        if parent is not None:
            children.setdefault(parent, []).append(cid)
    found, todo = set(), [category_id]
    while todo:
        cid = todo.pop()
        if cid in found:
            continue
        found.add(cid)
        todo.extend(children.get(cid, []))
    return found


def _same_text(a: str, b: str) -> bool:
    return (a or "").strip().casefold() == (b or "").strip().casefold()


def target_matches(target, variant, categories: set[int]) -> bool:
    """All filled fields of the row must match the variant. `categories` = the product's category line."""
    product = variant.product
    if target.variant_id and target.variant_id != variant.id:
        return False
    if target.product_id and target.product_id != product.id:
        return False
    if target.brand_id and target.brand_id != product.brand_id:
        return False
    if target.category_id and target.category_id not in categories:
        return False
    if target.size and not _same_text(target.size, variant.size):
        return False
    return not (target.color and not _same_text(target.color, variant.color))


def promotion_matches(promotion, variant, categories: set[int]) -> bool:
    return any(target_matches(t, variant, categories) for t in promotion.targets.all())


class PromotionFinder:
    """Finds the best running promotion for variants of one store, branch and moment."""

    def __init__(self, store, branch=None, at=None):
        self.store = store
        self.promotions = list(running_promotions(store, branch, at))
        self._tree = None

    def _categories(self, variant) -> set[int]:
        category_id = variant.product.category_id
        if category_id is None:
            return set()
        if self._tree is None:
            self._tree = category_tree(self.store)
        return category_line(category_id, self._tree)

    def best(self, variant, list_price=None) -> PromoPrice | None:
        """Lowest price wins. Same price: the older promotion. None when nothing gives a discount."""
        if not self.promotions:
            return None
        list_price = money(variant.effective_price if list_price is None else list_price)
        categories = self._categories(variant)
        best = None
        for promotion in self.promotions:
            if not promotion_matches(promotion, variant, categories):
                continue
            discount = unit_discount(promotion, list_price)
            if discount > 0 and (best is None or discount > best.discount):
                best = PromoPrice(promotion=promotion, discount=discount, price=list_price - discount)
        return best


def resolve_price(variant, branch, at=None) -> PromoPrice | None:
    """Best promotion for one variant (see PromotionFinder for many)."""
    return PromotionFinder(variant.store_id, branch, at).best(variant)


def matching_variants(promotion):
    """Variants of the store that this promotion's targets match (dates and branches not checked)."""
    tree = None
    rule = Q()
    for target in promotion.targets.all():
        row = Q()
        if target.variant_id:
            row &= Q(pk=target.variant_id)
        if target.product_id:
            row &= Q(product_id=target.product_id)
        if target.brand_id:
            row &= Q(product__brand_id=target.brand_id)
        if target.category_id:
            if tree is None:
                tree = category_tree(promotion.store_id)
            row &= Q(product__category_id__in=category_with_children(target.category_id, tree))
        if target.size:
            row &= Q(size__iexact=target.size.strip())
        if target.color:
            row &= Q(color__iexact=target.color.strip())
        rule |= row
    if not rule:
        return ProductVariant.objects.none()
    return (
        ProductVariant.objects.for_store(promotion.store_id)
        .filter(rule, is_active=True, product__is_active=True)
        .select_related("product")
        .order_by("product__name", "product_id", "id")
    )
