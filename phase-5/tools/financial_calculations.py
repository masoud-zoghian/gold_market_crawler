# PHASE 5.3.4.1 - FINANCIAL CALCULATIONS

from decimal import Decimal, InvalidOperation

# --------------------------------------------------
# INPUT VALIDATION
# --------------------------------------------------

def to_decimal(value, field_name):
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be numeric.")

    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field_name} must be numeric.")

    if not result.is_finite():
        raise ValueError(f"{field_name} must be finite.")

    return result


def positive_decimal(value, field_name):
    result = to_decimal(value, field_name)

    if result <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")

    return result

# --------------------------------------------------
# 1. GOLD CALCULATIONS
# --------------------------------------------------

def calculate_gold_value(
    weight_grams,
    price_per_gram,
    karat=18,
    price_karat=18
):
    weight = positive_decimal(weight_grams, "weight_grams")
    price = positive_decimal(price_per_gram, "price_per_gram")
    karat = positive_decimal(karat, "karat")
    price_karat = positive_decimal(price_karat, "price_karat")

    if karat > 24 or price_karat > 24:
        raise ValueError("Karat cannot exceed 24.")

    adjusted_price = price * karat / price_karat

    return {
        "weight_grams": weight,
        "karat": karat,
        "price_per_gram": adjusted_price,
        "total_value": weight * adjusted_price
    }

# --------------------------------------------------
# 2. COIN CALCULATIONS
# --------------------------------------------------

def calculate_coin_intrinsic_value(
    weight_grams,
    purity,
    gold_24k_price_per_gram
):
    weight = positive_decimal(weight_grams, "weight_grams")
    purity = positive_decimal(purity, "purity")
    price = positive_decimal(
        gold_24k_price_per_gram,
        "gold_24k_price_per_gram"
    )

    if purity > 1:
        raise ValueError("Purity must be between 0 and 1.")

    intrinsic_value = weight * purity * price

    return {
        "weight_grams": weight,
        "purity": purity,
        "intrinsic_value": intrinsic_value
    }


def calculate_coin_premium(market_price, intrinsic_value):
    market = positive_decimal(market_price, "market_price")
    intrinsic = positive_decimal(intrinsic_value, "intrinsic_value")

    difference = market - intrinsic
    premium_percent = (difference / intrinsic) * Decimal("100")

    return {
        "market_price": market,
        "intrinsic_value": intrinsic,
        "difference": difference,
        "premium_percent": premium_percent
    }

# --------------------------------------------------
# 3. GENERAL FINANCIAL CALCULATIONS
# --------------------------------------------------

def calculate_percentage_change(old_value, new_value):
    old = positive_decimal(old_value, "old_value")
    new = to_decimal(new_value, "new_value")

    change = new - old

    return {
        "difference": change,
        "percentage_change": (change / old) * Decimal("100")
    }


def calculate_profit_loss(buy_total, current_total):
    buy = positive_decimal(buy_total, "buy_total")
    current = to_decimal(current_total, "current_total")
    difference = current - buy

    return {
        "buy_total": buy,
        "current_total": current,
        "profit_loss": difference,
        "percentage": (difference / buy) * Decimal("100")
    }

# --------------------------------------------------
# 4. MASS UNIT CONVERSION
# --------------------------------------------------

MASS_UNITS_IN_GRAMS = {
    "mg": Decimal("0.001"),
    "g": Decimal("1"),
    "kg": Decimal("1000"),
}


def convert_mass(value, from_unit, to_unit):
    amount = to_decimal(value, "value")

    if amount < 0:
        raise ValueError("value cannot be negative.")

    if from_unit not in MASS_UNITS_IN_GRAMS:
        raise ValueError("Unsupported source unit.")

    if to_unit not in MASS_UNITS_IN_GRAMS:
        raise ValueError("Unsupported target unit.")

    grams = amount * MASS_UNITS_IN_GRAMS[from_unit]
    converted = grams / MASS_UNITS_IN_GRAMS[to_unit]

    return {
        "value": amount,
        "from_unit": from_unit,
        "to_unit": to_unit,
        "result": converted
    }
