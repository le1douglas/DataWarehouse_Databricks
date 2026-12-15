"""The csv of a walk's journal entries: one row per absolute position of the walk, from the start, what the walk page
reads and writes, the review grid edits, and Submit copies as it is.

What the dataset fills its rows with is here: the walk's absolute positions. A row is a JournalEntry
(journal_entry.py), written as it is. The file's format and mechanics are the shared WorkInProgressCsv's.
"""

from datetime import date

from _shared.core.warehouse.rooms import get_room_names
from _shared.core.work_in_progress_csv import WorkInProgressCsv
from journal_entries.core.journal_entry.journal_entry import AbsolutePosition, JournalEntry
from journal_entries.settings import WALKS


class JournalEntryCsv(WorkInProgressCsv[JournalEntry]):
    """The csv of the walk of the name in WALKS, journal_entries/<walk>.csv: one row per absolute position of the
    walk, in walk order.

    - one csv per walk, a day's: each walk is done once a day. deleted by Submit, made again from the day's copy:
      opened again the same day, the walk shows what was submitted, and a Submit again is a correction. the next day,
      with no copy of the day, it starts new: every row in_progress, its values empty
    - a row in_progress holds what is typed in its card, written at each change, and what the review or a Submit
      that failed set in it
    - the walk page writes one row at a time, by its key (write_row, reset_row). the review page sets values in place
    """

    # its bronze table is brnz_journal_entries, and its submission a load of it (the shared Submission)
    DATASET = "journal_entries"
    ROW = JournalEntry

    def __init__(self, walk_name: str, today: date) -> None:
        super().__init__(walk_name, today)
        self._walk = WALKS[walk_name]

    def get_keys(self) -> list[AbsolutePosition]:
        """Every absolute position of the walk, in walk order: its rooms in walk order (get_room_names), in each
        every spot of a bench, then the next bench."""
        walk = self._walk
        rooms = get_room_names(walk.assigned_stage, walk.room_time)
        return [(room, bench, spot) for room in rooms for bench in walk.benches for spot in walk.spots]
