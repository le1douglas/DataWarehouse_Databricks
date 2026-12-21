"""A GroSens reading: one row of the day's draft, a flowering room side, every field text as in its draft. What the
file is, its draft and its rules for Submit, is grosens_readings_draft.py."""

from dataclasses import dataclass
from typing import ClassVar

from _shared.core.work_in_progress_row import WorkInProgressRow


@dataclass
class GrosensReading(WorkInProgressRow):
    """The readings of a room side, typed in the grid: every value a number, as text."""

    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room", "room_side")

    room: str
    room_side: str
    ec_min: str
    ec_max: str
    wc_min: str
    wc_max: str
