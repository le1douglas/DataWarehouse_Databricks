"""A convenience for the person typing, not a check of the data: staging judges it."""

import re

# a separator alone is not a number: staging would make it null, and a pair of them would pass as nothing typed
# [0-9], not \d: python's \d matches the digits of every script, such as ３, which staging cannot cast
_TYPED_VALUE = re.compile(r"([0-9]+[.,]?[0-9]*|[.,][0-9]+)?")
_DECIMAL_SEPARATOR = "."


def read_decimal_input(text: str) -> str | None:
    """A Dutch keyboard's number pad types , for the separator."""
    if _TYPED_VALUE.fullmatch(text) is None:
        return None
    return text.replace(",", _DECIMAL_SEPARATOR)
