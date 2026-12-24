from dataclasses import dataclass
from typing import ClassVar

from _shared.core.draft_row import DraftRow


@dataclass
class GrosensReading(DraftRow):
    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room", "room_side")

    room: str
    room_side: str
    ec_min: str
    ec_max: str
    wc_min: str
    wc_max: str
