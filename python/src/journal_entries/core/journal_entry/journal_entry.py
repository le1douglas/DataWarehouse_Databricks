"""Every field is text, as the draft stores it, never reckoned with: a value the review set, such as 2x, is shown
and written again as it is. Staging judges it."""

from dataclasses import dataclass, replace
from datetime import datetime
from typing import ClassVar

from _shared.core.draft_row import MEASURED, NOT_AVAILABLE, SKIPPED, DraftRow, is_set

METRICS = ("ph", "ec", "temperature")
# up to 9999, so staging's range test still judges it
ML_DIGITS = 4
DECIMALS = {"ph": 2, "ec": 2, "temperature": 1}

type AbsolutePosition = tuple[str, ...]


@dataclass
class JournalEntry(DraftRow):
    """It never reads the clock: the moment of a confirm or a skip is given."""

    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room", "bench", "spot")

    device: str
    room: str
    bench: str
    spot: str
    ml: str
    ec: str
    ph: str
    temperature: str
    remarks: str

    def is_ready(self) -> bool:
        if not self.has_reading():
            return True
        values = (self.ml, *(getattr(self, metric) for metric in METRICS))
        return all(is_set(value) for value in values)

    def has_reading(self) -> bool:
        return self.reading_status != SKIPPED

    def make_skipped(self, timestamp: datetime) -> "JournalEntry":
        """A copy, so it is unchanged should the write fail."""
        skipped = replace(
            self,
            device="",
            remarks=self.remarks.strip(),
            ml=NOT_AVAILABLE,
            **dict.fromkeys(METRICS, NOT_AVAILABLE),
        )
        skipped.mark(SKIPPED, timestamp)
        return skipped

    def with_live_values(self, live_values: dict[str, str]) -> "JournalEntry":
        return replace(self, **live_values)

    def make_confirmed(self, device: str, timestamp: datetime) -> "JournalEntry":
        """A copy, so it is unchanged should the write fail."""
        confirmed = replace(self, device=device, remarks=self.remarks.strip())
        confirmed.mark(MEASURED, timestamp)
        return confirmed
