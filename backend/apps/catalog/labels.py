"""Barcode label data (docs/BUSINESS_RULES.md §7). Cost is never part of a label."""

from decimal import ROUND_FLOOR, Decimal

from apps.core.exceptions import BusinessError

from . import selectors
from .models import ProductVariant

MAX_COPIES = 500
MAX_LABELS = 5000


def default_copies(variant: ProductVariant, stock: Decimal | None) -> int:
    """Piece units: one tag per piece in stock. Meter/yard: one tag per roll."""
    if variant.product.unit.allow_decimal:
        return 1
    if stock is None or stock <= 0:
        return 0
    return int(stock.to_integral_value(rounding=ROUND_FLOOR))


def build_labels(*, store, branch, variant_ids=(), product_ids=(), copies=None) -> dict:
    """Label rows for the chosen variants (and every active variant of the chosen products).

    `copies` maps variant id → copies wanted; missing ids get the default.
    """
    copies = copies or {}
    variant_ids = list(dict.fromkeys(variant_ids))
    product_ids = list(dict.fromkeys(product_ids))
    if not variant_ids and not product_ids:
        raise BusinessError("Choose at least one item.", "empty_lines")

    base = ProductVariant.objects.for_store(store.id).select_related("product__unit")
    by_id = {v.pk: v for v in base.filter(pk__in=variant_ids)}
    missing = [vid for vid in variant_ids if vid not in by_id]
    if missing:
        raise BusinessError("Some items were not found.", "variant_not_found", fields={"variant": missing})

    chosen = [by_id[vid] for vid in variant_ids]
    if product_ids:
        found = set(base.filter(product_id__in=product_ids).values_list("product_id", flat=True))
        if set(product_ids) - found:
            raise BusinessError("Some products were not found.", "not_found")
        seen = {v.pk for v in chosen}
        extra = base.filter(product_id__in=product_ids, is_active=True, product__is_active=True).order_by(
            "product_id", "id"
        )
        chosen += [v for v in extra if v.pk not in seen]

    stock = selectors.stock_map([v.pk for v in chosen], branch)
    rows, total = [], 0
    for v in chosen:
        unit = v.product.unit
        count = copies.get(v.pk)
        if count is None:
            count = default_copies(v, stock.get(v.pk))
        count = min(max(int(count), 0), MAX_COPIES)
        total += count
        rows.append(
            {
                "variant": v.pk,
                "product_name": v.product.name,
                "article_no": v.product.article_no,
                "size": v.size,
                "color": v.color,
                "unit": unit.short_name,
                "allow_decimal": unit.allow_decimal,
                "price": v.effective_price,
                "sku": v.sku if store.label_show_sku else "",
                "barcode": v.barcode,
                "stock": stock.get(v.pk, Decimal("0")),
                "copies": count,
            }
        )
    if total > MAX_LABELS:
        raise BusinessError(
            f"Too many labels ({total}). Print at most {MAX_LABELS} at a time.", "too_many_labels"
        )
    return {
        "store_name": store.name,
        "label_mode": store.label_mode,
        "show_sku": store.label_show_sku,
        "lines": rows,
    }
