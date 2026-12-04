"""
Catalog business actions (docs/BUSINESS_RULES.md §3–§5).

- A product is created with its variant grid in one step: only filled cells become variants.
- Variant price/cost NULL = use the product's base value.
- SKU = ARTICLE-SIZE-COLOR, barcode = 12 digits; both editable and unique per store.
- Unit is locked once a product has stock movements (or sales, later).
- Cost is ignored when the user may not see cost.
"""

import re

from django.db import transaction

from apps.core.exceptions import BusinessError
from apps.core.money import money, qty
from apps.core.permissions import can_see_cost
from apps.inventory.models import MovementType, StockMovement
from apps.inventory.services import move_stock

from .models import Brand, Category, Color, Product, ProductVariant, Unit

# ------------------------------------------------------------------ helpers


def _clean_text(value, max_len: int) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:max_len]


def _owned(model, store_id, pk, field: str, *, active_only=True):
    if pk in (None, ""):
        return None
    qs = model.objects.for_store(store_id).filter(pk=pk)
    if active_only and hasattr(model, "is_active"):
        qs = qs.filter(is_active=True)
    obj = qs.first()
    if obj is None:
        raise BusinessError("Not found.", f"invalid_{field}", fields={field: ["Choose a valid option."]})
    return obj


def _sku_part(text: str) -> str:
    return re.sub(r"[^A-Z0-9.\-]+", "", text.upper()).strip("-")


def make_sku(store_id, article_no: str, size: str, color: str, exclude_pk=None) -> str:
    parts = [p for p in (_sku_part(article_no), _sku_part(size), _sku_part(color)) if p]
    base = "-".join(parts) or "ITEM"
    sku, n = base, 2
    qs = ProductVariant.objects.for_store(store_id)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(sku__iexact=sku).exists():
        sku = f"{base}-{n}"
        n += 1
    return sku


def make_barcode(store_id) -> str:
    """12 digits starting with 2 (in-store range, never clashes with factory EAN-13 codes)."""
    qs = ProductVariant.objects.for_store(store_id)
    n = qs.count() + 1
    while True:
        code = f"2{store_id % 1000:03d}{n:08d}"
        if not qs.filter(barcode=code).exists():
            return code
        n += 1


def next_article_no(store_id) -> str:
    qs = Product.objects.for_store(store_id)
    n = qs.count() + 1
    while qs.filter(article_no__iexact=f"A-{n:04d}").exists():
        n += 1
    return f"A-{n:04d}"


def remember_colors(store_id, names) -> dict[str, str]:
    """Add new colors to the store list. Returns {lower name: saved spelling}."""
    result = {}
    for name in {n for n in names if n}:
        existing = Color.objects.for_store(store_id).filter(name__iexact=name).first()
        if existing is None:
            existing = Color.objects.create(store_id=store_id, name=name)
        result[name.lower()] = existing.name
    return result


def _check_article(store_id, article_no, exclude_pk=None) -> str:
    article_no = _clean_text(article_no, 40)
    if not article_no:
        return next_article_no(store_id)
    qs = Product.objects.for_store(store_id).filter(article_no__iexact=article_no)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise BusinessError(
            "This article number is already used.", "article_taken", fields={"article_no": ["Already used."]}
        )
    return article_no


def _check_code_unique(store_id, field: str, value: str, exclude_pk=None) -> str:
    value = _clean_text(value, 80 if field == "sku" else 40)
    if not value:
        raise BusinessError(
            f"{field.upper()} is required.", f"{field}_required", fields={field: ["Required."]}
        )
    if field == "barcode" and not re.fullmatch(r"[A-Za-z0-9\-]+", value):
        raise BusinessError(
            "Use letters and numbers only.", "bad_barcode", fields={field: ["Invalid barcode."]}
        )
    qs = ProductVariant.objects.for_store(store_id).filter(**{f"{field}__iexact": value})
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise BusinessError(
            f"This {field.upper()} is already used by another item.",
            f"{field}_taken",
            fields={field: ["Taken."]},
        )
    return value.upper() if field == "sku" else value


def _override(value, base):
    """A variant price equal to the base is stored as NULL (follows the base later)."""
    if value in (None, ""):
        return None
    value = money(value)
    if value < 0:
        raise BusinessError("Price cannot be negative.", "bad_price")
    return None if base is not None and value == base else value


def unit_is_locked(product: Product) -> bool:
    return StockMovement.objects.filter(variant__product=product).exists()


# ------------------------------------------------------------------ variants


def _create_variants(
    *, user, branch, product: Product, rows: list[dict], allow_cost: bool
) -> list[ProductVariant]:
    store_id = product.store_id
    allow_decimal = product.unit.allow_decimal

    cleaned = []
    seen = set()
    for row in rows:
        size = _clean_text(row.get("size"), 40)
        color = _clean_text(row.get("color"), 40)
        key = (size.lower(), color.lower())
        if key in seen:
            raise BusinessError(
                f"Size {size or '-'} and color {color or '-'} are listed twice.", "duplicate_variant"
            )
        seen.add(key)
        quantity = qty(row.get("quantity") or "0", allow_decimal=allow_decimal)
        if quantity < 0:
            raise BusinessError("Opening stock cannot be negative.", "bad_quantity")
        cleaned.append((size, color, quantity, row))

    colors = remember_colors(store_id, [c for _, c, _, _ in cleaned])
    existing = {
        (v.size.lower(), v.color.lower())
        for v in ProductVariant.objects.filter(product=product).only("size", "color")
    }

    variants = []
    for size, color, quantity, row in cleaned:
        color = colors.get(color.lower(), color)
        if (size.lower(), color.lower()) in existing:
            raise BusinessError(
                f"{size or 'No size'} / {color or 'no color'} already exists for this product.",
                "variant_exists",
            )
        barcode = row.get("barcode")
        variant = ProductVariant.objects.create(
            store_id=store_id,
            product=product,
            size=size,
            color=color,
            sku=make_sku(store_id, product.article_no, size, color),
            barcode=_check_code_unique(store_id, "barcode", barcode) if barcode else make_barcode(store_id),
            sale_price=_override(row.get("sale_price"), product.sale_price),
            cost_price=_override(row.get("cost_price"), product.cost_price) if allow_cost else None,
            low_stock_level=qty(row.get("low_stock_level") or "0", allow_decimal=True),
        )
        variant.product = product  # reuse loaded unit
        if quantity > 0:
            move_stock(
                variant=variant,
                branch=branch,
                quantity=quantity,
                movement_type=MovementType.OPENING,
                user=user,
                unit_cost=variant.effective_cost,
            )
        variants.append(variant)
    return variants


# ------------------------------------------------------------------- actions


@transaction.atomic
def create_product_with_variants(*, user, branch, data: dict) -> Product:
    """
    data: name, article_no?, category?, brand?, unit, sale_price, cost_price?, gender?, fabric?, season?,
          description?, variants: [{size, color, quantity, sale_price?, cost_price?, barcode?}]
    Opening stock goes to `branch`.
    """
    store_id = user.store_id
    allow_cost = can_see_cost(user)
    name = _clean_text(data.get("name"), 150)
    if not name:
        raise BusinessError("Product name is required.", "name_required", fields={"name": ["Required."]})

    category = _owned(Category, store_id, data.get("category"), "category")
    unit_id = data.get("unit") or (category.default_unit_id if category else None)
    unit = _owned(Unit, store_id, unit_id, "unit")
    if unit is None:
        raise BusinessError("Choose a unit.", "unit_required", fields={"unit": ["Required."]})

    product = Product.objects.create(
        store_id=store_id,
        name=name,
        article_no=_check_article(store_id, data.get("article_no")),
        category=category,
        brand=_owned(Brand, store_id, data.get("brand"), "brand"),
        unit=unit,
        gender=data.get("gender") or "",
        fabric=_clean_text(data.get("fabric"), 60),
        season=_clean_text(data.get("season"), 40),
        sale_price=money(data.get("sale_price")),
        cost_price=money(data["cost_price"])
        if allow_cost and data.get("cost_price") not in (None, "")
        else None,
        description=str(data.get("description") or ""),
    )
    if product.sale_price < 0 or (product.cost_price is not None and product.cost_price < 0):
        raise BusinessError("Price cannot be negative.", "bad_price")

    rows = data.get("variants") or [{"size": "", "color": "", "quantity": data.get("quantity") or "0"}]
    _create_variants(user=user, branch=branch, product=product, rows=rows, allow_cost=allow_cost)
    return product


@transaction.atomic
def add_variants(*, user, branch, product: Product, rows: list[dict]) -> list[ProductVariant]:
    """New sizes/colors for an existing product (new stock arrived)."""
    if not rows:
        raise BusinessError("Add at least one size or color.", "empty_lines")
    product = Product.objects.select_related("unit").get(pk=product.pk)
    return _create_variants(
        user=user, branch=branch, product=product, rows=rows, allow_cost=can_see_cost(user)
    )


@transaction.atomic
def update_product(*, user, product: Product, data: dict) -> Product:
    """
    Change product details. Never changes stock.
    Base price/cost changes follow to variants without their own value.
    """
    store_id = product.store_id
    if "name" in data:
        product.name = _clean_text(data["name"], 150) or product.name
    if "article_no" in data:
        new_article = _clean_text(data["article_no"], 40)
        if new_article and new_article.lower() != product.article_no.lower():
            product.article_no = _check_article(store_id, new_article, exclude_pk=product.pk)
    if "category" in data:
        product.category = _owned(Category, store_id, data["category"], "category")
    if "brand" in data:
        product.brand = _owned(Brand, store_id, data["brand"], "brand")
    if "unit" in data and data["unit"] and int(data["unit"]) != product.unit_id:
        if unit_is_locked(product):
            raise BusinessError(
                "The unit cannot change after stock or sales. Create a new product instead.",
                "unit_locked",
                fields={"unit": ["Locked."]},
            )
        new_unit = _owned(Unit, store_id, data["unit"], "unit")
        if not new_unit.allow_decimal:
            for v in product.variants.all():
                if v.low_stock_level != v.low_stock_level.to_integral_value():
                    v.low_stock_level = v.low_stock_level.to_integral_value()
                    v.save(update_fields=["low_stock_level"])
        product.unit = new_unit
    for field in ("gender", "fabric", "season", "description"):
        if field in data:
            setattr(product, field, data[field] or "")
    if "is_active" in data:
        product.is_active = bool(data["is_active"])
    if "sale_price" in data:
        product.sale_price = money(data["sale_price"])
        if product.sale_price < 0:
            raise BusinessError("Price cannot be negative.", "bad_price")
    if "cost_price" in data and can_see_cost(user):
        product.cost_price = money(data["cost_price"]) if data["cost_price"] not in (None, "") else None
    product.save()
    # Variant overrides that now equal the base become NULL again.
    product.variants.filter(sale_price=product.sale_price).update(sale_price=None)
    if product.cost_price is not None:
        product.variants.filter(cost_price=product.cost_price).update(cost_price=None)
    return product


@transaction.atomic
def update_variant(*, user, variant: ProductVariant, data: dict) -> ProductVariant:
    store_id = variant.store_id
    product = variant.product
    if "sku" in data:
        variant.sku = _check_code_unique(store_id, "sku", data["sku"], exclude_pk=variant.pk)
    if "barcode" in data:
        variant.barcode = _check_code_unique(store_id, "barcode", data["barcode"], exclude_pk=variant.pk)
    if "sale_price" in data:
        variant.sale_price = _override(data["sale_price"], product.sale_price)
    if "cost_price" in data and can_see_cost(user):
        variant.cost_price = _override(data["cost_price"], product.cost_price)
    if "low_stock_level" in data:
        level = qty(data["low_stock_level"] or "0", allow_decimal=product.unit.allow_decimal)
        if level < 0:
            raise BusinessError("Low stock level cannot be negative.", "bad_quantity")
        variant.low_stock_level = level
    if "is_active" in data:
        variant.is_active = bool(data["is_active"])
    variant.save()
    return variant


# ------------------------------------------------------------------- setup


def check_unit_change(unit: Unit, data: dict) -> None:
    """allow_decimal is fixed once any product uses the unit (old quantities would break)."""
    if (
        "allow_decimal" in data
        and bool(data["allow_decimal"]) != unit.allow_decimal
        and unit.products.exists()
    ):
        raise BusinessError(
            "This unit is used by products, so whole/decimal cannot change. Create a new unit.",
            "unit_in_use",
            fields={"allow_decimal": ["Unit in use."]},
        )


def clean_size_values(values) -> list[str]:
    out, seen = [], set()
    for raw in values or []:
        value = _clean_text(raw, 40)
        if value and value.lower() not in seen:
            seen.add(value.lower())
            out.append(value)
    if not out:
        raise BusinessError("Add at least one size.", "sizes_required", fields={"values": ["Add sizes."]})
    return out
