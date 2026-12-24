from _shared.core.draft import Draft
from _shared.core.warehouse.rooms.rooms import get_room_names
from journal_entries.core.journal_entry.journal_entry import AbsolutePosition, JournalEntry
from journal_entries.settings import WALKS


class JournalEntryDraft(Draft[JournalEntry]):
    DATASET = "journal_entries"
    ROW = JournalEntry

    def __init__(self, walk_name: str) -> None:
        super().__init__(walk_name)
        self._walk = WALKS[walk_name]

    def get_keys(self) -> list[AbsolutePosition]:
        walk = self._walk
        rooms = get_room_names(walk.assigned_stage, walk.room_time)
        return [(room, bench, spot) for room in rooms for bench in walk.benches for spot in walk.spots]
