from nicegui import events, ui

from _shared.core import clock
from _shared.ui.confirm_dialog import ConfirmDialog
from _shared.ui.page_layout import fill_screen_height
from _shared.ui.status_bar import StatusBar
from journal_entries import page_urls
from journal_entries.core.journal_entry.journal_entry import AbsolutePosition, JournalEntry
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft
from journal_entries.core.walk.walk import Direction, Walk, get_walk_title, is_review_allowed
from journal_entries.pages.walk.ui.connect_dialog import ConnectDialog
from journal_entries.pages.walk.ui.journal_entry_card import JournalEntryCard, format_bench_spot_label
from journal_entries.pages.walk.ui.pen_link import link_pen
from journal_entries.pages.walk.ui.room_panels import RoomPanels
from journal_entries.pages.walk.ui.room_selector import RoomSelector
from journal_entries.pages.walk.ui.walk_complete_dialog import WalkCompleteDialog
from journal_entries.settings import ALWAYS_ALLOW_REVIEW, USE_MOCK_PEN, WALKS

# outside the fields and from the ml alike
ARROW_DIRECTIONS = {
    "ArrowLeft": Direction.LEFT,
    "ArrowRight": Direction.RIGHT,
    "ArrowUp": Direction.UP,
    "ArrowDown": Direction.DOWN,
}
ROOM_STEPS = {"PageUp": -1, "PageDown": 1}
CONFIRM_KEY = "Enter"
SKIP_KEY = "s"


@ui.page(page_urls.WALK)
async def draw_walk_page(name: str) -> None:
    if name not in WALKS:
        ui.navigate.to(page_urls.HOME)
        return
    # kept after a Submit, new once its last Submit was before today
    draft = JournalEntryDraft(name)
    draft.open(clock.today())
    # one visitor at a time works on the draft
    WalkPage(name, Walk(draft))


class WalkPage:
    def __init__(self, name: str, walk: Walk) -> None:
        self._walk = walk
        self._review_url = page_urls.get_walk_review_url(name)
        ui.page_title(get_walk_title(name))
        # the cards fill what the status bar leaves, more scrolls in the room panels
        fill_screen_height()

        self._pen, attach_connect = link_pen(
            USE_MOCK_PEN.get(), on_live=walk.receive_live_value, on_error=_notify_error
        )
        ConnectDialog(self._pen, attach_connect)

        status_bar = StatusBar(back_url=page_urls.HOME)
        with status_bar.center:
            self._room_selector = RoomSelector(walk.open_room, has_room=walk.has_room, on_move=self._move_room)
        with status_bar.right:
            self._review_button = self._draw_review_button()

        self._confirm_dialog = ConfirmDialog()
        self._walk_complete_dialog = WalkCompleteDialog(self._review_url)
        # in the ml the card passes the keys on, in the remarks none
        ui.keyboard(on_key=self._press_by_key)
        self._room_panels = RoomPanels(self._draw_cards, walk.get_room_index())

    def _draw_review_button(self) -> ui.button:
        button = ui.button("Review and submit", icon="table_view", on_click=lambda: ui.navigate.to(self._review_url))
        button.props("flat").set_enabled(self._is_review_allowed())
        with button:
            ui.tooltip("All measurements must be taken before reviewing").bind_visibility_from(
                button, "enabled", backward=lambda enabled: not enabled
            )
        return button

    def _draw_cards(self) -> None:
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
        self._room_selector.set_room(self._walk.open_room)
        self._room_panels.show(self._walk.get_room_index())
        self._review_button.set_enabled(self._is_review_allowed())

    def _show_if_complete(self) -> None:
        if self._walk.is_complete():
            self._walk_complete_dialog.open()

    # its public methods are its cards' actions (CardActions)

    def is_confirm_allowed(self) -> bool:
        return self._walk.is_confirm_allowed()

    def write(self, entry: JournalEntry) -> None:
        self._walk.write(entry)

    def _is_review_allowed(self) -> bool:
        return is_review_allowed(self._walk.draft, ALWAYS_ALLOW_REVIEW.get())

    def _press_by_key(self, event: events.KeyEventArguments) -> None:
        if event.action.keydown:
            self.press(event.key.name)

    def press(self, key: str) -> None:
        if key in ARROW_DIRECTIONS:
            self._move(ARROW_DIRECTIONS[key])
        elif key in ROOM_STEPS:
            self._move_room(ROOM_STEPS[key])
        elif key == CONFIRM_KEY:
            self.confirm()
        elif key == SKIP_KEY:
            self.skip()

    def _move_room(self, step: int) -> None:
        if self._walk.move_room(step):
            self._show_room()

    def _move(self, direction: Direction) -> None:
        if self._walk.move(direction):
            self._show_room()

    def select(self, position: AbsolutePosition) -> None:
        self._walk.select(position)
        self._show_room()

    def confirm(self) -> None:
        """No toast: the card turning green says it."""
        if self._walk.is_confirm_allowed():
            self._walk.confirm(self._pen.name)
            self._show_room()
            self._show_if_complete()

    def skip(self) -> None:
        """No toast: the card turning grey says it."""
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
