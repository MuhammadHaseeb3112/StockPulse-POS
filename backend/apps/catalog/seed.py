"""
Default units and size sets a new store gets, by store type (docs/BUSINESS_RULES.md §3–§4).

Seeding only adds what is missing. It never removes or changes the store's own data.
"""

CLOTHING = "clothing"
FOOTWEAR = "footwear"
BOTH = "both"

PIECE = ("Piece", "pc", False)
CLOTHING_UNITS = [
    # name, short name, allow decimal
    PIECE,
    ("Meter", "m", True),
    ("Yard / Gaz", "yd", True),
]
FOOTWEAR_UNITS = [PIECE]

CLOTHING_SIZE_SETS = [
    ("Shirt sizes", ["S", "M", "L", "XL", "XXL"]),
    ("Pant waist", ["28", "30", "32", "34", "36", "38", "40"]),
    (
        "Kids age",
        ["2-3Y", "3-4Y", "4-5Y", "5-6Y", "6-7Y", "7-8Y", "8-9Y", "9-10Y", "10-11Y", "11-12Y", "12-13Y"],
    ),
    ("Fabric width", ["Small", "Medium", "Large"]),
]
FOOTWEAR_SIZE_SETS = [
    ("Men shoes (UK)", ["6", "7", "8", "9", "10", "11"]),
    ("Women shoes (UK)", ["3", "4", "5", "6", "7", "8"]),
    ("Kids shoes", ["C8", "C9", "C10", "C11", "C12", "C13", "1", "2"]),
    ("Shoes (EU)", ["36", "37", "38", "39", "40", "41", "42", "43", "44", "45", "46"]),
]

# Kept for old imports: the clothing defaults.
DEFAULT_UNITS = CLOTHING_UNITS
DEFAULT_SIZE_SETS = CLOTHING_SIZE_SETS


def defaults_for(store_type: str) -> tuple[list, list]:
    """(units, size sets) for a store type. Unknown or missing type = clothing."""
    if store_type == FOOTWEAR:
        return FOOTWEAR_UNITS, FOOTWEAR_SIZE_SETS
    if store_type == BOTH:
        return CLOTHING_UNITS, CLOTHING_SIZE_SETS + FOOTWEAR_SIZE_SETS
    return CLOTHING_UNITS, CLOTHING_SIZE_SETS


def seed_store_catalog(store, *, unit_model=None, size_set_model=None) -> None:
    """Create the default units and size sets for a store's type. Safe to run twice."""
    if unit_model is None or size_set_model is None:
        from .models import SizeSet, Unit

        unit_model, size_set_model = Unit, SizeSet

    # Old migrations pass a historical Store without store_type: treat it as clothing.
    units, size_sets = defaults_for(getattr(store, "store_type", CLOTHING))
    for name, short, decimal in units:
        if not unit_model.objects.filter(store=store, name__iexact=name).exists():
            unit_model.objects.create(store=store, name=name, short_name=short, allow_decimal=decimal)
    for name, values in size_sets:
        if not size_set_model.objects.filter(store=store, name__iexact=name).exists():
            size_set_model.objects.create(store=store, name=name, values=values)
