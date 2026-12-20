"""What a cell of a GroSens reading takes: a number, typed on any keyboard. A convenience for the person typing, not a
check of the data: staging judges it, such as a range."""

import re

# a value as it may be typed: digits 0 to 9 with at most one decimal separator, . or ,, and at least one digit. empty
# too. what staging cannot cast, cast_select makes null, so a pair of them would pass as nothing typed:
# - a separator alone is not a number
# - [0-9], not \d: python's \d matches the digits of every script, such as ３ or ٤, which staging cannot cast
_TYPED_VALUE = re.compile(r"([0-9]+[.,]?[0-9]*|[.,][0-9]+)?")
# the decimal separator of the draft, the one staging reads: a , typed becomes it
_DECIMAL_SEPARATOR = "."


def read_decimal_input(text: str) -> str | None:
    """The number typed, its , made ., the separator staging reads: a Dutch keyboard's number pad types ,. None for
    anything but digits 0 to 9 with at most one decimal separator, a separator alone included."""
    if _TYPED_VALUE.fullmatch(text) is None:
        return None
    return text.replace(",", _DECIMAL_SEPARATOR)
