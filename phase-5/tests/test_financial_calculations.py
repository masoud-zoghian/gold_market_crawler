
# ==================================================
# PHASE 5.3.4.2 - FINANCIAL CALCULATIONS TESTS
# ==================================================

import sys
import unittest
from pathlib import Path
from decimal import Decimal

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE_5_DIR = PROJECT_ROOT / "phase-5"

sys.path.insert(0, str(PHASE_5_DIR))

from tools.financial_calculations import (
    calculate_gold_value,
    calculate_coin_intrinsic_value,
    calculate_coin_premium,
    calculate_percentage_change,
    calculate_profit_loss,
    convert_mass,
)


class TestFinancialCalculations(unittest.TestCase):

    def test_gold_value(self):
        result = calculate_gold_value(
            weight_grams=2,
            price_per_gram=10_000_000,
            karat=18,
            price_karat=18
        )
        self.assertEqual(
            result["total_value"],
            Decimal("20000000")
        )

    def test_gold_karat_adjustment(self):
        result = calculate_gold_value(
            weight_grams=1,
            price_per_gram=10_000_000,
            karat=24,
            price_karat=18
        )
        self.assertEqual(
            result["total_value"],
            Decimal("13333333.33333333333333333333")
        )

    def test_coin_intrinsic_value(self):
        result = calculate_coin_intrinsic_value(
            weight_grams=8,
            purity=Decimal("0.9"),
            gold_24k_price_per_gram=10_000_000
        )
        self.assertEqual(
            result["intrinsic_value"],
            Decimal("72000000.0")
        )

    def test_coin_premium(self):
        result = calculate_coin_premium(
            market_price=80_000_000,
            intrinsic_value=72_000_000
        )
        self.assertEqual(
            result["difference"],
            Decimal("8000000")
        )
        self.assertEqual(
            result["premium_percent"],
            Decimal("11.11111111111111111111111111")
        )

    def test_percentage_change(self):
        result = calculate_percentage_change(100, 120)
        self.assertEqual(
            result["percentage_change"],
            Decimal("20.0")
        )

    def test_profit_loss(self):
        result = calculate_profit_loss(100, 125)
        self.assertEqual(
            result["profit_loss"],
            Decimal("25")
        )
        self.assertEqual(
            result["percentage"],
            Decimal("25.00")
        )

    def test_mass_conversion(self):
        result = convert_mass(2, "kg", "g")
        self.assertEqual(
            result["result"],
            Decimal("2000")
        )

    def test_zero_weight_rejected(self):
        with self.assertRaises(ValueError):
            calculate_gold_value(0, 10_000_000)

    def test_invalid_karat_rejected(self):
        with self.assertRaises(ValueError):
            calculate_gold_value(1, 10_000_000, karat=25)

    def test_invalid_purity_rejected(self):
        with self.assertRaises(ValueError):
            calculate_coin_intrinsic_value(8, 1.5, 10_000_000)

    def test_negative_mass_rejected(self):
        with self.assertRaises(ValueError):
            convert_mass(-1, "kg", "g")

    def test_unsupported_unit_rejected(self):
        with self.assertRaises(ValueError):
            convert_mass(1, "tola", "g")

    def test_non_finite_value_rejected(self):
        with self.assertRaises(ValueError):
            calculate_gold_value("NaN", 10_000_000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
