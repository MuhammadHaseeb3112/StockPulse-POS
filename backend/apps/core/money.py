"""
Money and quantity helpers. Golden rule 2: money is Decimal, never float.

- money(): 2 decimal places, ROUND_HALF_UP (how shops round: 0.005 -> 0.01).
- qty():   3 decimal places (meters / yards), with an optional whole-number check.
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .exceptions import BusinessError

TWO_PLACES = Decimal("0.01")
THREE_PLACES = Decimal("0.001")
ZERO = Decimal("0.00")


def _to_decimal(value, *, what: str) -> Decimal:
    if isinstance(value, float):
        # A float has already lost precision. Send money as a string or Decimal.
        raise TypeError(f"{what} must not be a float. Use a string or Decimal.")
    if isinstance(value, bool) or value is None:
        raise BusinessError(f"Invalid {what}.", code=f"invalid_{what}")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise BusinessError(f"Invalid {what}: {value!r}.", code=f"invalid_{what}") from exc
    if not result.is_finite():
        raise BusinessError(f"Invalid {what}: {value!r}.", code=f"invalid_{what}")
    return result


def money(value) -> Decimal:
    """Round a money value to 2 places. Accepts Decimal, int or str."""
    return _to_decimal(value, what="amount").quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def qty(value, *, allow_decimal: bool = True) -> Decimal:
    """
    Round a quantity to 3 places. When the unit does not allow decimals (Piece),
    the value must be a whole number.
    """
    result = _to_decimal(value, what="quantity").quantize(THREE_PLACES, rounding=ROUND_HALF_UP)
    if not allow_decimal and result != result.to_integral_value():
        raise BusinessError("This unit takes whole numbers only.", code="quantity_must_be_whole")
    return result


def money_str(value) -> str:
    """Money as a string with 2 decimals, as the API sends it."""
    return f"{money(value):.2f}"


def check_payment_amount(amount: Decimal, *, field: str = "amount") -> Decimal:
    """
    One payment line (till payment or vasooli) may not be more than MAX_PAYMENT_AMOUNT.
    Stops typing mistakes like an extra row of zeros from reaching the cash book.
    """
    from django.conf import settings

    limit = money(getattr(settings, "MAX_PAYMENT_AMOUNT", 10_000_000))
    if amount > limit:
        message = f"One payment can be at most Rs {limit:,.2f}."
        raise BusinessError(message, "amount_too_large", fields={field: [message]})
    return amount
