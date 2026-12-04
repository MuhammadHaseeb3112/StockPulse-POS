"""Default units and size sets every new store gets (docs/BUSINESS_RULES.md §3–§4)."""

DEFAULT_UNITS = [
    # name, short name, allow decimal
    ("Piece", "pc", False),
    ("Meter", "m", True),
    ("Yard / Gaz", "yd", True),
]

DEFAULT_SIZE_SETS = [
    ("Shirt sizes", ["S", "M", "L", "XL", "XXL"]),
    ("Pant waist", ["28", "30", "32", "34", "36", "38", "40"]),
    (
        "Kids age",
        ["2-3Y", "3-4Y", "4-5Y", "5-6Y", "6-7Y", "7-8Y", "8-9Y", "9-10Y", "10-11Y", "11-12Y", "12-13Y"],
    ),
    ("Fabric width", ["Small", "Medium", "Large"]),
]


def seed_store_catalog(store, *, unit_model=None, size_set_model=None) -> None:
    """Create the default units and size sets for a store. Safe to run twice."""
    if unit_model is None or size_set_model is None:
        from .models import SizeSet, Unit

        unit_model, size_set_model = Unit, SizeSet

    for name, short, decimal in DEFAULT_UNITS:
        if not unit_model.objects.filter(store=store, name__iexact=name).exists():
            unit_model.objects.create(store=store, name=name, short_name=short, allow_decimal=decimal)
    for name, values in DEFAULT_SIZE_SETS:
        if not size_set_model.objects.filter(store=store, name__iexact=name).exists():
            size_set_model.objects.create(store=store, name=name, values=values)
