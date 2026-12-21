"""A journal entry: one reading and its metadata, one row of the walk's draft. No UI and no database, so it is tested
without a browser.

One per absolute position of the walk, filled in any order: what its card shows and what the draft writes, as it is. It
is the same entry before and after it is confirmed, only marked. Every rule of what a journal entry needs, by its
reading_status, is here. The draft, its rows together, is journal_entry_draft.py.

Every field is text, as the draft stores it: none of them is reckoned with, so a value the review set, such as 2x, is
shown and written again as it is. Staging judges it. "" is not filled yet, n.a not taken.
"""

from dataclasses import dataclass, replace
from datetime import datetime
from typing import ClassVar

from _shared.core.work_in_progress_row import MEASURED, NOT_AVAILABLE, SKIPPED, WorkInProgressRow, is_set

# the live values, by the name the pen gives them
METRICS = ("ph", "ec", "temperature")
# the most digits of an ml, the mask of its field: up to 9999, so staging's range test still judges it
ML_DIGITS = 4
# the decimals of each live value, kept as text when the pen sends it
DECIMALS = {"ph": 2, "ec": 2, "temperature": 1}

# room, bench and spot: which journal entry of the walk it is, its key
type AbsolutePosition = tuple[str, ...]


@dataclass
class JournalEntry(WorkInProgressRow):
    """One reading at a spot of a room.

    - live values (ph, ec, temperature): the pen's, set at confirm (with_live_values), n.a when skipped. until then
      the walk's (Walk.live_values), never written while it is unconfirmed
    - ml, remarks: typed by the user, empty for none, written at each change. remarks is optional
    - read from the draft as it is: an unconfirmed one too, with what is typed in it
    - reading_status: in_progress, until it is confirmed (measured) or skipped
    - date_time, device: set when it is confirmed or skipped, with its reading_status (mark), at the moment given:
      it never reads the clock
    - confirmed: not in_progress (is_in_progress). measured or skipped
    """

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
        """It has what it needs to be confirmed.

        - with a reading (in_progress): the ml and every live value, none of them empty or n.a
        - without (skipped): nothing
        """
        if not self.has_reading():
            return True
        values = (self.ml, *(getattr(self, metric) for metric in METRICS))
        return all(is_set(value) for value in values)

    def has_reading(self) -> bool:
        """It has a reading: ml and live values. Every reading_status but skipped, in_progress too."""
        return self.reading_status != SKIPPED

    def make_skipped(self, timestamp: datetime) -> "JournalEntry":
        """A copy of it, skipped at the timestamp, as it is written: its remarks kept.

        A copy, so it is unchanged should the write fail.
        - no reading: no device, the ml and live values n.a, not taken
        - remarks of spaces only: none
        """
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
        """A copy of it, with the pen's live values, by metric: what is_ready and make_confirmed judge."""
        return replace(self, **live_values)

    def make_confirmed(self, device: str, timestamp: datetime) -> "JournalEntry":
        """A copy of it, measured, as it is written: taken by the device at the timestamp.

        A copy, so it is unchanged should the write fail.
        - remarks of spaces only: none
        """
        confirmed = replace(self, device=device, remarks=self.remarks.strip())
        confirmed.mark(MEASURED, timestamp)
        return confirmed
