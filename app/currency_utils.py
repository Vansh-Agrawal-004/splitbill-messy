import re
from decimal import Decimal

_AMOUNT_PATTERN = re.compile(r"[0-9]+\.[0-9]{2}\Z")


def parse_amount(value):
    if not isinstance(value, str) or _AMOUNT_PATTERN.fullmatch(value) is None:
        raise ValueError("Amount must be a positive rupee string with two decimal places")
    amount = Decimal(value)
    if amount <= 0:
        raise ValueError("Amount must be positive")
    return amount
