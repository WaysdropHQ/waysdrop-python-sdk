"""Money on the multi-stop routes travels as integer minor units in a decimal string
(`{"amountMinor": "250000", "currency": "NGN"}` is NGN 2,500.00), so no amount ever
passes through a float. These helpers convert to and from `int` without losing precision."""

import re

from waysdrop.types import MoneyInput, MoneyWire

_WIRE_MINOR = re.compile(r"-?(0|[1-9][0-9]*)")
# The server's input rule: 0, or up to 18 digits without a leading zero.
_INPUT_MINOR = re.compile(r"(0|[1-9][0-9]{0,17})")
_CURRENCY = re.compile(r"[A-Z]{3}")


def parse_minor_units(m: MoneyWire) -> int:
    """The amount of a `MoneyWire` as an `int` of minor units. Raises `ValueError` when
    `amountMinor` is not an integer string ("1.5" and "01" are refused). O(digits)."""
    amount = m["amountMinor"]
    if not isinstance(amount, str) or not _WIRE_MINOR.fullmatch(amount):
        raise ValueError(f'amountMinor must be an integer string, got "{amount}"')
    return int(amount)


def minor_units(amount: int, currency: str) -> MoneyInput:
    """A `MoneyInput` from integer minor units. Raises `ValueError` for a `bool`, a `float`,
    a negative or 10**18-and-over amount, or a currency that is not three upper-case
    letters, before anything is sent. O(digits)."""
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise ValueError("amount must be an int of minor units")
    text = str(amount)
    if not _INPUT_MINOR.fullmatch(text):
        raise ValueError("amount must be 0 or a positive integer of at most 18 digits")
    if not isinstance(currency, str) or not _CURRENCY.fullmatch(currency):
        raise ValueError("currency must be an ISO 4217 code such as NGN")
    return {"amountMinor": text, "currency": currency}
