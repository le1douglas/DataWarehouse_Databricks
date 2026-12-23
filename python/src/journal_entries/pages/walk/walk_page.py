"""The page of a walk, /journal_entries/<walk>: the pen, the room selector, and the journal entries of the open
room, every spot of every bench of the walk (settings.py).

The walk is chosen before the pen is connected and the draft is read: each walk has its rooms and its own draft,
and moving to another walk loads another page, so the pen is connected again.

The walk page is used only with a pen connected: without one, a dialog that cannot be closed covers it, with
Connect pen, and goes once a pen connects. The page under it stays as it is: what is typed, and the live
values last received, until the pen that connects sends its own.

The walk page (WalkPage) draws and asks; the walk (core/walk/walk.py) decides: which room is open, which entry is
selected, when a confirm is allowed, and every read and write of the draft. Each card (ui/journal_entry_card.py) is
drawn again after a selection, a confirm, a delete, and a move to another room (ui/room_selector.py).

The page knows nothing of the pen's bytes: the pen, a OnePen connected by the browser over Web Bluetooth
(core/pens/one_pen.py), gives it decoded values through callbacks. What the browser says of it reaches it through
the page (ui/pen_link.py).
"""

from nicegui import events, ui

from _shared.core import clock
from _shared.core.warehouse.submission import is_loading, open_draft
from _shared.ui.confirm_dialog import ConfirmDialog
from _shared.ui.page_layout import fill_screen_height
from _shared.ui.status_bar import StatusBar
from journal_entries import page_urls
from journal_entries.core.journal_entry.journal_entry import AbsolutePosition, JournalEntry
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft
from journal_entries.core.walk.walk import Walk, get_walk_title, is_review_allowed
from journal_entries.pages.walk.ui.connect_dialog import ConnectDialog
from journal_entries.pages.walk.ui.journal_entry_card import JournalEntryCard, format_bench_spot_label
from journal_entries.pages.walk.ui.pen_link import link_pen
from journal_entries.pages.walk.ui.room_panels import RoomPanels
from journal_entries.pages.walk.ui.room_selector import RoomSelector
from journal_entries.pages.walk.ui.walk_complete_dialog import WalkCompleteDialog
from journal_entries.settings import ALWAYS_ALLOW_REVIEW, USE_MOCK_PEN, WALKS

# the keys of the page, by the name the browser gives them, outside the fields and from the ml alike
# - an arrow: the walk's direction through the cards of the open room
ARROW_DIRECTIONS = {"ArrowLeft": "left", "ArrowRight": "right", "ArrowUp": "up", "ArrowDown": "down"}
# - page up and down: the step through the rooms, the previous and the next
ROOM_STEPS = {"PageUp": -1, "PageDown": 1}
# - confirm and skip the selected entry
CONFIRM_KEY = "Enter"
SKIP_KEY = "s"


@ui.page(page_urls.WALK)
async def draw_walk_page(name: str) -> None:
    """The walk of the name, such as morning. Another name goes back to the app's start, a walk whose submission
    loads to its review page, as the page opens: Databricks asked once. A load started while the page is open, such as
    from another tab, is seen on a reload."""
    if name not in WALKS:
        ui.navigate.to(page_urls.HOME)
        return
    today = clock.today()
    # kept after a Submit, new once its run has ended and started before today
    draft = JournalEntryDraft(name)
    await open_draft(draft, today)
    # its review page shows the load until it ends: the draft is not changed while it is loaded
    if await is_loading(draft):
        ui.navigate.to(page_urls.get_walk_review_url(name))
        return
    # local to the page. one visitor at a time works on the draft
    WalkPage(name, Walk(draft))


class WalkPage:
    """The page of one walk: draws it, and passes every click, key and pen value to the walk, then shows what the walk
    decided.

    - the pen: the one the settings dialog sets, read as the page opens (link_pen)
    - every card drawn again after a selection, a confirm, a skip, a delete and a move to another room (show_room)
    - the actions of its cards (CardActions, journal_entry_card.py): its public methods
    """

    def __init__(self, name: str, walk: Walk) -> None:
        self._walk = walk
        self._review_url = page_urls.get_walk_review_url(name)
        ui.page_title(get_walk_title(name))
        # the cards fill what the status bar leaves, more scrolls in the room panels
        fill_screen_height()

        # the values go to the selected entry
        self._pen, attach_connect = link_pen(
            USE_MOCK_PEN.get(), on_live=walk.receive_live_value, on_error=_notify_error
        )
        ConnectDialog(self._pen, attach_connect)

        status_bar = StatusBar(back_url=page_urls.HOME)
        with status_bar.center:
            self._room_selector = RoomSelector(walk.open_room, has_room=walk.has_room, on_move=self._move_room)
        with status_bar.right:
            self._review_button = self._draw_review_button()

        # the dialogs of the page: a delete, and the walk complete
        self._confirm_dialog = ConfirmDialog()
        self._walk_complete_dialog = WalkCompleteDialog(self._review_url)
        # the keys outside the fields. in the ml the card passes them on, in the remarks none (JournalEntryCard)
        ui.keyboard(on_key=self._press_by_key)
        self._room_panels = RoomPanels(self._draw_cards, walk.get_room_index())

    def _draw_review_button(self) -> ui.button:
        """Review and submit, enabled once the walk may be reviewed, why it is disabled in a tooltip shown only
        then."""
        button = ui.button("Review and submit", icon="table_view", on_click=lambda: ui.navigate.to(self._review_url))
        button.props("flat").set_enabled(self._is_review_allowed())
        with button:
            ui.tooltip("All measurements must be taken before reviewing").bind_visibility_from(
                button, "enabled", backward=lambda enabled: not enabled
            )
        return button

    def _draw_cards(self) -> None:
        """The cards of the open room, from the walk, Drip on top, Drain below."""
        walk = self._walk
        # grow: the height the status bar leaves. auto-rows-[1fr]: rows of one height, never under what a card holds
        with ui.grid().classes("w-full grow auto-rows-[1fr] grid-cols-1 sm:grid-cols-2 gap-4"):
            for entry in walk.get_entries(walk.open_room):
                position = entry.get_key()
                card = JournalEntryCard(
                    entry, is_selected=position == walk.selected, live_values=walk.live_values, actions=self
                )
                # selected by a key, a confirm or a delete, it may be out of view, such as on the mother walk
                if position == walk.selected:
                    card.scroll_into_view()

    def _show_room(self) -> None:
        """The open room of the walk, which a confirm or skip may have changed: its name and its cards, slid in when
        it is another room. Review, which a confirm, skip or delete may have allowed or not."""
        self._room_selector.set_room(self._walk.open_room)
        self._room_panels.show(self._walk.get_room_index())
        self._review_button.set_enabled(self._is_review_allowed())

    def _show_if_complete(self) -> None:
        """The walk complete dialog, after the confirm or skip of the last entry: only an unconfirmed entry is
        confirmed or skipped, so a walk complete after one has just been completed."""
        if self._walk.is_complete():
            self._walk_complete_dialog.open()

    # its public methods are its cards' actions (CardActions): is_confirm_allowed, write, press, select, confirm,
    # skip and ask_delete. the keys and the room selector call them too

    def is_confirm_allowed(self) -> bool:
        return self._walk.is_confirm_allowed()

    def write(self, entry: JournalEntry) -> None:
        """What is typed in an entry, written at each change."""
        self._walk.write(entry)

    def _is_review_allowed(self) -> bool:
        return is_review_allowed(self._walk.draft, ALWAYS_ALLOW_REVIEW.get())

    def _press_by_key(self, event: events.KeyEventArguments) -> None:
        if event.action.keydown:
            self.press(event.key.name)

    def press(self, key: str) -> None:
        """A key by the name the browser gives it, outside the fields and from the ml alike. Any other: nothing."""
        if key in ARROW_DIRECTIONS:
            self._move(ARROW_DIRECTIONS[key])
        elif key in ROOM_STEPS:
            self._move_room(ROOM_STEPS[key])
        elif key == CONFIRM_KEY:
            self.confirm()
        elif key == SKIP_KEY:
            self.skip()

    def _move_room(self, step: int) -> None:
        """Moves to the room step rooms away: what is typed in every card is kept, so nothing to ask. Drawn again only
        when the room changed."""
        if self._walk.move_room(step):
            self._show_room()

    def _move(self, direction: str) -> None:
        """Moves the selection in the direction. Drawn again only when it moved."""
        if self._walk.move(direction):
            self._show_room()

    def select(self, position: AbsolutePosition) -> None:
        self._walk.select(position)
        self._show_room()

    def confirm(self) -> None:
        """Confirm and Enter both come here. No toast: the card turning green says it."""
        if self._walk.is_confirm_allowed():
            self._walk.confirm(self._pen.name)
            self._show_room()
            self._show_if_complete()

    def skip(self) -> None:
        """Skip and S both come here. None selected: S outside the fields, the room complete. No toast: the card
        turning grey says it."""
        if self._walk.get_selected_entry() is not None:
            self._walk.skip()
            self._show_room()
            self._show_if_complete()

    async def ask_delete(self, position: AbsolutePosition) -> None:
        label = format_bench_spot_label(position)
        if await self._confirm_dialog.ask(f"Delete the readings of {label}?", "Delete", "delete"):
            self._walk.delete(position)
            self._show_room()
            ui.notify(f"{label} deleted", type="info")


def _notify_error(message: str) -> None:
    ui.notify(message, type="negative")
