from datetime import datetime

from _shared.core.draft import Draft
from _shared.core.draft_row import ReadingStatus
from _shared.core.warehouse.rooms.rooms import get_room_names
from grosens_readings.core.grosens_reading import GrosensReading
from grosens_readings.settings import ROOM_STAGE

ROOM_SIDES = ("left", "right")

# one draft, whatever the day
DRAFT_NAME = "grosens"
type RoomSide = tuple[str, str]


class GrosensReadingsDraft(Draft[GrosensReading]):
    DATASET = "grosens_readings"
    ROW = GrosensReading

    def __init__(self) -> None:
        super().__init__(DRAFT_NAME)

    def get_keys(self) -> list[RoomSide]:
        return [(room, side) for room in get_room_names(ROOM_STAGE) for side in ROOM_SIDES]

    def _prepare_for_submit_custom_rules(self, rows: list[GrosensReading], now: datetime) -> None:
        """One moment on every row, so a draft sent is always one day."""
        for row in rows:
            row.mark(ReadingStatus.MEASURED if row.has_value() else ReadingStatus.SKIPPED, now)
