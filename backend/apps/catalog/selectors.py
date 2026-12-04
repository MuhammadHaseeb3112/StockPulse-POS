"""Read queries for the catalog (kept out of views to avoid N+1 queries)."""

from decimal import Decimal

from django.db.models import Exists, OuterRef, Prefetch, Q

from apps.inventory.models import StockItem, StockMovement

from .models import Product, ProductVariant


def products_for_store(store_id):
    return (
        Product.objects.for_store(store_id)
        .select_related("unit", "category", "brand")
        .prefetch_related(Prefetch("variants", queryset=ProductVariant.objects.order_by("id")))
    )


def stock_map(variant_ids, branch) -> dict[int, Decimal]:
    rows = StockItem.objects.filter(variant_id__in=list(variant_ids), branch=branch).values_list(
        "variant_id", "quantity"
    )
    return dict(rows)


def locked_product_ids(product_ids) -> set[int]:
    return set(
        StockMovement.objects.filter(variant__product_id__in=list(product_ids))
        .values_list("variant__product_id", flat=True)
        .distinct()
    )


def search_products(qs, term: str):
    term = term.strip()
    if not term:
        return qs
    return qs.filter(
        Q(name__icontains=term)
        | Q(article_no__icontains=term)
        | Q(variants__sku__icontains=term)
        | Q(variants__barcode=term)
    ).distinct()


def low_stock_products(qs, branch):
    """Products that have an active variant at or below its low-stock level in this branch."""
    ids = low_stock_variant_ids(qs.values("variants"), branch)
    return qs.filter(variants__in=ids).distinct()


def low_stock_variant_ids(variant_ids_qs, branch):
    """Active variants whose stock here is at or below low_stock_level (no stock row = 0)."""
    variants = ProductVariant.objects.filter(pk__in=variant_ids_qs, is_active=True).values_list(
        "pk", "low_stock_level"
    )
    stock = stock_map([pk for pk, _ in variants], branch)
    return [pk for pk, level in variants if stock.get(pk, Decimal("0")) <= level]


def cost_missing_products(qs):
    """Products where at least one variant has no cost (own or product)."""
    missing_variant = ProductVariant.objects.filter(product=OuterRef("pk"), cost_price__isnull=True)
    return qs.filter(Q(cost_price__isnull=True) & Exists(missing_variant)).distinct()
