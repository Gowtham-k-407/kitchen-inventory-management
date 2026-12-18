from decimal import Decimal
from enum import Enum

from kim_common.errors import BusinessRuleError


class UnitDimension(str, Enum):
    MASS = "MASS"
    VOLUME = "VOLUME"
    COUNT = "COUNT"


_UNIT_DEFINITIONS: dict[str, tuple[UnitDimension, Decimal]] = {
    "kg": (UnitDimension.MASS, Decimal("1000")),
    "g": (UnitDimension.MASS, Decimal("1")),
    "l": (UnitDimension.VOLUME, Decimal("1000")),
    "ml": (UnitDimension.VOLUME, Decimal("1")),
    "pcs": (UnitDimension.COUNT, Decimal("1")),
    "pkt": (UnitDimension.COUNT, Decimal("1")),
}

_UNIT_ALIASES: dict[str, str] = {
    "kilogram": "kg",
    "kilograms": "kg",
    "kg": "kg",
    "gram": "g",
    "grams": "g",
    "g": "g",
    "litre": "l",
    "litres": "l",
    "liter": "l",
    "liters": "l",
    "l": "l",
    "millilitre": "ml",
    "millilitres": "ml",
    "milliliter": "ml",
    "milliliters": "ml",
    "ml": "ml",
    "piece": "pcs",
    "pieces": "pcs",
    "pcs": "pcs",
    "pc": "pcs",
    "packet": "pkt",
    "packets": "pkt",
    "pkt": "pkt",
    "pkts": "pkt",
}


def normalize_unit(unit: str) -> str:
    key = unit.strip().lower()
    if key not in _UNIT_ALIASES:
        raise BusinessRuleError(f"Unsupported unit of measurement: '{unit}'", code="UNSUPPORTED_UNIT")
    return _UNIT_ALIASES[key]


def get_unit_dimension(unit: str) -> UnitDimension:
    canonical = normalize_unit(unit)
    return _UNIT_DEFINITIONS[canonical][0]


def convert_quantity(quantity: Decimal | float | int, from_unit: str, to_unit: str) -> Decimal:
    src = normalize_unit(from_unit)
    dst = normalize_unit(to_unit)
    qty = Decimal(str(quantity))

    if src == dst:
        return qty

    src_dim, src_factor = _UNIT_DEFINITIONS[src]
    dst_dim, dst_factor = _UNIT_DEFINITIONS[dst]

    if src_dim != dst_dim:
        raise BusinessRuleError(
            f"Cannot convert incompatible units '{src}' ({src_dim.value}) to '{dst}' ({dst_dim.value})",
            code="INCOMPATIBLE_UNITS",
        )
    if src_dim == UnitDimension.COUNT and src != dst:
        raise BusinessRuleError(
            f"Cannot implicitly convert count units '{src}' to '{dst}' without explicit pack size",
            code="INCOMPATIBLE_COUNT_UNITS",
        )

    return (qty * src_factor) / dst_factor
