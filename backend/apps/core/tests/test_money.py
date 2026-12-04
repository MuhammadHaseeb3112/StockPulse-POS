from decimal import Decimal

from django.test import SimpleTestCase

from apps.core.exceptions import BusinessError
from apps.core.money import money, money_str, qty


class MoneyTests(SimpleTestCase):
    def test_rounds_half_up_to_two_places(self):
        self.assertEqual(money("10.005"), Decimal("10.01"))
        self.assertEqual(money("10.004"), Decimal("10.00"))
        self.assertEqual(money("-10.005"), Decimal("-10.01"))

    def test_accepts_int_str_and_decimal(self):
        self.assertEqual(money(3700), Decimal("3700.00"))
        self.assertEqual(money(" 1500.5 "), Decimal("1500.50"))
        self.assertEqual(money(Decimal("0.1") + Decimal("0.2")), Decimal("0.30"))

    def test_float_is_rejected(self):
        with self.assertRaises(TypeError):
            money(0.1)

    def test_invalid_values_raise_business_error(self):
        for bad in ["abc", "", None, True, "NaN", "Infinity"]:
            with self.subTest(bad=bad), self.assertRaises(BusinessError) as ctx:
                money(bad)
            self.assertEqual(ctx.exception.code, "invalid_amount")

    def test_money_str(self):
        self.assertEqual(money_str("300"), "300.00")


class QtyTests(SimpleTestCase):
    def test_three_places(self):
        self.assertEqual(qty("2.5"), Decimal("2.500"))
        self.assertEqual(qty("1.2345"), Decimal("1.235"))

    def test_whole_number_units(self):
        self.assertEqual(qty("3", allow_decimal=False), Decimal("3.000"))
        self.assertEqual(qty("3.000", allow_decimal=False), Decimal("3.000"))
        with self.assertRaises(BusinessError) as ctx:
            qty("2.5", allow_decimal=False)
        self.assertEqual(ctx.exception.code, "quantity_must_be_whole")

    def test_float_is_rejected(self):
        with self.assertRaises(TypeError):
            qty(2.5)
