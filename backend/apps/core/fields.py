"""API input fields shared by all apps."""

import re
from decimal import Decimal

from rest_framework import serializers

from .exceptions import BusinessError

_PLAIN_NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)")
BAD_NUMBER_MESSAGE = "Enter a plain number, like 1500 or 1500.50."


class PlainDecimalField(serializers.DecimalField):
    """
    A DecimalField that takes plain numbers only. DRF's own field accepts "1e9", which let a
    cashier type an absurd amount; "NaN" and "Infinity" are refused too. Such values give the
    error code `bad_amount` for money, and `bad_quantity` for quantities (3 decimal places).
    """

    def _bad(self):
        message = BAD_NUMBER_MESSAGE
        code = "bad_quantity" if self.decimal_places == 3 else "bad_amount"
        raise BusinessError(message, code, fields={self.field_name or "amount": [message]})

    def to_internal_value(self, data):
        if isinstance(data, str):
            if not _PLAIN_NUMBER.fullmatch(data.strip()):
                self._bad()
        elif isinstance(data, float):
            if data != data or data in (float("inf"), float("-inf")):
                self._bad()
        elif isinstance(data, Decimal) and not data.is_finite():
            self._bad()
        return super().to_internal_value(data)
