"""A pen without a pen, for working on the walk page with no OnePen at hand (Pen in the settings dialog).

What the page reads of a OnePen, and nothing of Bluetooth:
- connected from the start, so the connect dialog stays closed
- Connect and disconnect only turn connected on and off
- every SEND_INTERVAL while connected, a live value of each metric, random but plausible: the page calls
  send_live_values (pages/walk/ui/pen_link.py)
"""

import random
from collections.abc import Callable

from journal_entries.core.pens.pen import Pen

# the name confirmed entries are written with, so a mock reading is never taken for a real one
NAME = "MOCK"
# every metric, the range its random values are drawn from, and the digits they keep
LIVE_RANGES = {"ph": (5.5, 6.5, 2), "ec": (1.5, 3.0, 2), "temperature": (18.0, 24.0, 1)}
# seconds between two sends of the live values
SEND_INTERVAL = 0.2


class MockPen(Pen):
    """A Pen in place of a OnePen. on_error is never called."""

    def __init__(
        self,
        on_live: Callable[[str, float | None], None],
        on_error: Callable[[str], None],
    ) -> None:
        self.on_live = on_live
        self.on_error = on_error
        self.connected = True
        self.connecting = False
        self.name = NAME

    def connect(self) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.connected = False

    def send_live_values(self) -> None:
        """A live value of each metric, while connected."""
        if self.connected:
            for metric, (low, high, digits) in LIVE_RANGES.items():
                self.on_live(metric, round(random.uniform(low, high), digits))
