from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Annotated, Any

from pydantic import BeforeValidator, PlainSerializer, WithJsonSchema

TWO_DP = Decimal("0.01")
ZERO = Decimal("0.00")


def quantize_2dp(value: Decimal | int | str) -> Decimal:
    """Convert an exact value to a 2-decimal-place Decimal using ROUND_HALF_UP.

    Floats and booleans are explicitly rejected to prevent binary rounding bugs.
    """
    if isinstance(value, bool | float):
        raise ValueError("Money values must not use float or bool")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise ValueError(f"Invalid money amount: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError("Money value must be finite")
    return dec.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _validate_money(value: Any) -> Decimal:
    if isinstance(value, Decimal | int | str):
        return quantize_2dp(value)
    raise ValueError("Money must be a decimal string, integer, or Decimal")


def _serialize_money(value: Decimal) -> str:
    return f"{quantize_2dp(value):.2f}"


Money = Annotated[
    Decimal,
    BeforeValidator(_validate_money),
    PlainSerializer(_serialize_money, return_type=str, when_used="json"),
    WithJsonSchema({"type": "string", "format": "decimal", "example": "1050.00"}),
]


def format_rs(value: Decimal | int | str) -> str:
    """Format a decimal amount as 'Rs. 1,200.00' for messages."""
    amount = quantize_2dp(value)
    return f"Rs. {amount:,.2f}"
