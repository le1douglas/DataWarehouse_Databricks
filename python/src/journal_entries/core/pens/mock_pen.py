"""For working on the walk page with no OnePen at hand."""

import random
from collections.abc import Callable

from journal_entries.core.journal_entry.journal_entry import Metric
from journal_entries.core.pens.pen import Pen

# so a mock reading is never taken for a real one
NAME = "MOCK"
LIVE_RANGES: dict[Metric, tuple[float, float, int]] = {
    "ph": (5.5, 6.5, 2),
    "ec": (1.5, 3.0, 2),
    "temperature": (18.0, 24.0, 1),
}
SEND_INTERVAL = 0.2


class MockPen(Pen):
    def __init__(
        self,
        on_live: Callable[[Metric, float | None], None],
        on_error: Callable[[str], None],
    ) -> None:
        self.on_live = on_live
        self.on_error = on_error
        self.connected = True
        self.connecting = False
        self.name = NAME

    def connect(self) -> None:
        self.connected = True

    def send_live_values(self) -> None:
        if self.connected:
            for metric, (low, high, digits) in LIVE_RANGES.items():
                self.on_live(metric, round(random.uniform(low, high), digits))
