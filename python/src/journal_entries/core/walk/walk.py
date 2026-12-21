"""The walk through the rooms, such as the morning walk: no UI, so it is tested without a browser."""

from _shared.core import clock
from _shared.core.work_in_progress_row import NOT_AVAILABLE
from journal_entries.core.journal_entry.journal_entry import DECIMALS, METRICS, AbsolutePosition, JournalEntry
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft

# the step of each direction through the open room, by the grid of two columns: left and right in walk order, up
# and down in the same column. one column, on a narrow screen, is not followed: a keyboard means a wide one
DIRECTION_STEPS = {"left": -1, "right": 1, "up": -2, "down": 2}


def get_walk_title(name: str) -> str:
    """The walk's name for people, such as Morning walk: its button, its pages' titles, its settings."""
    return f"{name.capitalize()} walk"


def is_review_allowed(draft: JournalEntryDraft, always_allow_review: bool) -> bool:
    """The walk of the draft may be reviewed, and so submitted: once it is complete, but always with always allow
    review set (the settings dialog's, given by the page)."""
    return always_allow_review or draft.is_complete()


class Walk:
    """The journal entries of the walk, the open room, the selected entry, and every read and write of the draft.

    - entries: one per absolute position, in walk order: rooms in their order, in each every spot of a bench, then
      the next bench, as the draft was made (JournalEntryDraft.get_keys). the draft is their only record: read again
      each time, never kept. what is typed in one is written at each change (write), each confirm, skip and delete
      writes its own row
    - rooms: the draft's, in the order of its rows (get_rooms), read once as the page opens, as no page adds or
      moves a row: never the walk's settings, so the rooms and the entries are never at odds
    - what it keeps is the page's, lost with it: the open room, the selection, and the pen's live values of the
      selected entry (live_values), never written until it is confirmed
    - a room is the entries with its name: there is no room object
    - open_room: the name of the room shown and worked on, set only by go_to_room
    - selected: the absolute position of the entry being measured, or None. set only by select: an unconfirmed
      entry of the open room
    - the pen is not its own: the page passes its values and its name
    - the moment of a confirm or a skip taken here, once, and given to the entry: no entry reads the clock
    """

    def __init__(self, draft: JournalEntryDraft) -> None:
        self.draft = draft
        # by metric, as text with its DECIMALS: empty until the pen sends one, n.a for one it has not got. one dict for
        # the page, changed in place: the selected card shows it (bind_text_from)
        self.live_values = dict.fromkeys(METRICS, "")
        self.open_room = ""
        self.selected: AbsolutePosition | None = None
        # the selected entry as last read or written here: for is_confirm_allowed only, asked several times a second
        self._selected_entry: JournalEntry | None = None
        # in memory: the room buttons ask for them ten times a second, for as long as the page is open
        self._rooms = list(dict.fromkeys(entry.room for entry in draft.read_rows()))
        # the first room of the list, for now
        self.go_to_room(self.get_rooms()[0])

    def get_rooms(self) -> list[str]:
        """The rooms of the walk, in walk order: those of the draft's rows, in their order."""
        return self._rooms

    def get_entries(self, room: str) -> list[JournalEntry]:
        """The entries of the room, in walk order, the draft read again."""
        return [entry for entry in self.draft.read_rows() if entry.room == room]

    def get_selected_entry(self) -> JournalEntry | None:
        """The selected entry, unconfirmed, the draft read again."""
        return None if self.selected is None else self.draft.read_row(self.selected)

    def select(self, position: AbsolutePosition | None) -> None:
        """Selects the entry at the position, or none. The only place the selection is set.

        - an entry must be unconfirmed and of the open room: a confirmed one is only deleted
        - another entry selected: the live values empty, so none read at the spot before is confirmed at this one
        """
        entry = None if position is None else self.draft.read_row(position)
        if entry is not None and not self._is_selectable(entry):
            raise ValueError(f"{position} is confirmed or not in room {self.open_room}")
        if position != self.selected:
            self.live_values.update(dict.fromkeys(METRICS, ""))
        self.selected = position
        self._selected_entry = entry

    def move(self, direction: str) -> bool:
        """Selects the nearest selectable entry in the direction from the selected one, as a tap would. True when
        the selection moved: none there, or nothing selected, and nothing changes.
        - left and right go round the room: past the last entry, the first
        - up and down stop at its edge: going round would change column"""
        if self.selected is None:
            return False
        step = DIRECTION_STEPS[direction]
        position = self._find_selectable(self._get_selected_index(), step, wrap=abs(step) == 1)
        if position is None:
            return False
        self.select(position)
        return True

    def go_to_room(self, name: str) -> None:
        """Opens the room and selects its first unconfirmed entry, none when it is complete. What is typed in its
        entries, and in those of every other room, is kept."""
        self.open_room = name
        self.select(self._find_selectable(-1, 1, wrap=False))

    def has_room(self, step: int) -> bool:
        """There is a room step rooms from the open one: -1 the one before, 1 the next. The rooms stop at the
        first and the last."""
        return 0 <= self.get_room_index() + step < len(self.get_rooms())

    def move_room(self, step: int) -> bool:
        """Opens the room step rooms from the open one, as go_to_room. True when it moved: none there, and nothing
        changes."""
        if not self.has_room(step):
            return False
        self.go_to_room(self.get_rooms()[self.get_room_index() + step])
        return True

    def is_complete(self) -> bool:
        """Every entry of every room is confirmed: no row of the draft in_progress."""
        return self.draft.is_complete()

    def get_room_index(self) -> int:
        """The place of the open room in the walk, 0 for the first."""
        return self.get_rooms().index(self.open_room)

    def receive_live_value(self, metric: str, value: float | None) -> None:
        """A live value of the pen, for the selected entry, as text with its DECIMALS. None: one the pen has not got,
        n.a. Dropped when none is selected."""
        if self.selected is not None:
            self.live_values[metric] = NOT_AVAILABLE if value is None else f"{value:.{DECIMALS[metric]}f}"

    def write(self, entry: JournalEntry) -> None:
        """Writes the entry to its row of the draft, as it is, every field: what is typed in it, at each change."""
        self.draft.write_row(entry)
        if entry.get_key() == self.selected:
            self._selected_entry = entry

    def is_confirm_allowed(self) -> bool:
        """The selected entry is ready, with the live values.

        - the one thing not read from the draft again: the Confirm button asks it ten times a second, for as long as the
          page is open. confirm reads the draft and judges again
        """
        entry = self._selected_entry
        return entry is not None and entry.with_live_values(self.live_values).is_ready()

    def confirm(self, device: str) -> None:
        """Confirms the selected entry as taken by the device now, with the live values, then selects the next."""
        entry = self.get_selected_entry()
        if entry is None:
            raise ValueError("no entry is selected")
        taken = entry.with_live_values(self.live_values)
        if not taken.is_ready():
            raise ValueError("the selected entry is not ready to be confirmed")
        self.write(taken.make_confirmed(device, clock.now()))
        self._select_next()

    def skip(self) -> None:
        """Confirms the selected entry as skipped now: no pen needed, its remarks kept. Then selects the next."""
        entry = self.get_selected_entry()
        if entry is None:
            raise ValueError("no entry is selected")
        self.write(entry.make_skipped(clock.now()))
        self._select_next()

    def delete(self, position: AbsolutePosition) -> None:
        """Empties the confirmed entry at the position, of the open room, and selects it."""
        if self.draft.read_row(position).is_in_progress():
            raise ValueError(f"{position} is not confirmed")
        self.draft.reset_row(position)
        self.select(position)

    def _select_next(self) -> None:
        """The next unconfirmed entry of the open room after the one just confirmed, round the room as the right
        arrow goes. When it is complete, the next room is opened, the last room excepted: nothing selected then."""
        position = self._find_selectable(self._get_selected_index(), 1, wrap=True)
        if position is None and self.move_room(1):
            return
        self.select(position)

    def _get_selected_index(self) -> int:
        """The place of the selected entry in the open room, 0 for the first. Only called with one selected."""
        positions = [entry.get_key() for entry in self.get_entries(self.open_room)]
        return positions.index(self.selected)

    def _is_selectable(self, entry: JournalEntry) -> bool:
        """Unconfirmed and of the open room: a confirmed entry is only deleted."""
        return entry.is_in_progress() and entry.room == self.open_room

    def _find_selectable(self, start: int, step: int, wrap: bool) -> AbsolutePosition | None:
        """The first selectable entry of the open room after the index start, stepping by step in walk order: 1
        the next, -1 the one before, 2 the next in the same column of two. Every search of the selection.
        - start -1, step 1, no wrap: the first selectable entry of the room
        - wrap: round the room, past the last entry the first, the start itself left out
        - no wrap: stops at the edge of the room
        None when there is none."""
        entries = self.get_entries(self.open_room)
        if wrap:
            indexes = [(start + step * offset) % len(entries) for offset in range(1, len(entries))]
        else:
            end = len(entries) if step > 0 else -1
            indexes = list(range(start + step, end, step))
        ahead = (entries[i] for i in indexes)
        return next((entry.get_key() for entry in ahead if self._is_selectable(entry)), None)
