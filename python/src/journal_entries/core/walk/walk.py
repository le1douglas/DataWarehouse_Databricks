from enum import Enum

from _shared.core import clock
from _shared.core.draft_row import NOT_AVAILABLE
from journal_entries.core.journal_entry.journal_entry import (
    DECIMALS,
    METRICS,
    AbsolutePosition,
    JournalEntry,
    Metric,
)
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft


class Direction(Enum):
    # its step, by the grid of two columns. one column, on a narrow screen, is not followed: a keyboard means a wide one
    LEFT = -1
    RIGHT = 1
    UP = -2
    DOWN = 2


def get_walk_title(name: str) -> str:
    return f"{name.capitalize()} walk"


def is_review_allowed(draft: JournalEntryDraft, always_allow_review: bool) -> bool:
    return always_allow_review or draft.is_complete()


class Walk:
    """The draft is the entries' only record: read again each time, never kept. The rooms are read once, as no page adds
    or moves a row."""

    def __init__(self, draft: JournalEntryDraft) -> None:
        self.draft = draft
        # one dict for the page, changed in place: the selected card shows it (bind_text_from)
        self.live_values: dict[Metric, str] = dict.fromkeys(METRICS, "")
        self.open_room = ""
        self.selected: AbsolutePosition | None = None
        # for is_confirm_allowed only, asked several times a second
        self._selected_entry: JournalEntry | None = None
        # in memory: the room buttons ask for them ten times a second
        self._rooms = list(dict.fromkeys(entry.room for entry in draft.read_rows()))
        self.go_to_room(self.get_rooms()[0])

    def get_rooms(self) -> list[str]:
        return self._rooms

    def get_entries(self, room: str) -> list[JournalEntry]:
        return [entry for entry in self.draft.read_rows() if entry.room == room]

    def get_selected_entry(self) -> JournalEntry | None:
        return None if self.selected is None else self.draft.read_row(self.selected)

    def select(self, position: AbsolutePosition | None) -> None:
        """Another entry selected: the live values emptied, so none read at the spot before is confirmed at this one."""
        entry = None if position is None else self.draft.read_row(position)
        if entry is not None and not self._is_selectable(entry):
            raise ValueError(f"{position} is confirmed or not in room {self.open_room}")
        if position != self.selected:
            self.live_values.update(dict.fromkeys(METRICS, ""))
        self.selected = position
        self._selected_entry = entry

    def move(self, direction: Direction) -> bool:
        """Left and right go round the room. Up and down stop at its edge: going round would change column."""
        if self.selected is None:
            return False
        step = direction.value
        position = self._find_selectable(self._get_selected_index(), step, wrap=abs(step) == 1)
        if position is None:
            return False
        self.select(position)
        return True

    def go_to_room(self, name: str) -> None:
        self.open_room = name
        self.select(self._find_selectable(-1, 1, wrap=False))

    def has_room(self, step: int) -> bool:
        return 0 <= self.get_room_index() + step < len(self.get_rooms())

    def move_room(self, step: int) -> bool:
        if not self.has_room(step):
            return False
        self.go_to_room(self.get_rooms()[self.get_room_index() + step])
        return True

    def is_complete(self) -> bool:
        return self.draft.is_complete()

    def get_room_index(self) -> int:
        return self.get_rooms().index(self.open_room)

    def receive_live_value(self, metric: Metric, value: float | None) -> None:
        if self.selected is not None:
            self.live_values[metric] = NOT_AVAILABLE if value is None else f"{value:.{DECIMALS[metric]}f}"

    def write(self, entry: JournalEntry) -> None:
        self.draft.write_row(entry)
        if entry.get_key() == self.selected:
            self._selected_entry = entry

    def is_confirm_allowed(self) -> bool:
        """The one thing not read from the draft again: Confirm asks it ten times a second. confirm reads and judges
        again."""
        entry = self._selected_entry
        return entry is not None and entry.with_live_values(self.live_values).is_ready()

    def confirm(self, device: str) -> None:
        entry = self.get_selected_entry()
        if entry is None:
            raise ValueError("no entry is selected")
        taken = entry.with_live_values(self.live_values)
        if not taken.is_ready():
            raise ValueError("the selected entry is not ready to be confirmed")
        self.write(taken.make_confirmed(device, clock.now()))
        self._select_next()

    def skip(self) -> None:
        entry = self.get_selected_entry()
        if entry is None:
            raise ValueError("no entry is selected")
        self.write(entry.make_skipped(clock.now()))
        self._select_next()

    def delete(self, position: AbsolutePosition) -> None:
        if self.draft.read_row(position).is_in_progress():
            raise ValueError(f"{position} is not confirmed")
        self.draft.reset_row(position)
        self.select(position)

    def _select_next(self) -> None:
        """Round the room, as the right arrow goes. The room complete: the next room opened, the last excepted."""
        position = self._find_selectable(self._get_selected_index(), 1, wrap=True)
        if position is None and self.move_room(1):
            return
        self.select(position)

    def _get_selected_index(self) -> int:
        if self.selected is None:
            raise ValueError("no entry is selected")
        positions = [entry.get_key() for entry in self.get_entries(self.open_room)]
        return positions.index(self.selected)

    def _is_selectable(self, entry: JournalEntry) -> bool:
        return entry.is_in_progress() and entry.room == self.open_room

    def _find_selectable(self, start: int, step: int, wrap: bool) -> AbsolutePosition | None:
        """step: 1 the next, -1 the one before, 2 the next in the same column of two. wrap: round the room, the start
        itself left out."""
        entries = self.get_entries(self.open_room)
        if wrap:
            indexes = [(start + step * offset) % len(entries) for offset in range(1, len(entries))]
        else:
            end = len(entries) if step > 0 else -1
            indexes = list(range(start + step, end, step))
        ahead = (entries[i] for i in indexes)
        return next((entry.get_key() for entry in ahead if self._is_selectable(entry)), None)
