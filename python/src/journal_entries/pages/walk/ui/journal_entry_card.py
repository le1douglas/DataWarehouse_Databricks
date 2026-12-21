"""One journal entry of the drip and drain page as a card: what it shows, nothing of what it needs."""

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from nicegui import ui

from journal_entries.core.journal_entry.journal_entry import METRICS, ML_DIGITS, AbsolutePosition, JournalEntry

# a value not filled yet, empty, as the card shows it. n.a, not taken, is shown as it is
NOT_FILLED = "–"
# the look of the card by its status
CONFIRMED_LOOK = "bg-green-1"
SELECTED_LOOK = "ring-4 ring-blue-500"
# the live values of the selected entry, as the pen streams them. a confirmed one's are solid
STREAMING_LOOK = "animate-pulse"
# its pace, half of Tailwind's 2s. inline: it always wins over the class's own
STREAMING_PACE = "animation-duration: 1s"
# a tap anywhere on it selects it
UNCONFIRMED_LOOK = "cursor-pointer"
# the live values of an entry without a reading, greyed out: they are written n.a
GREYED_OUT = "opacity-30"


class CardActions(Protocol):
    """What a card asks of its page: the walk page (WalkPage) is one. Each is the page's, a card only calls it.

    - the entry's position where the act needs one: a card stands for one entry
    """

    def is_confirm_allowed(self) -> bool:
        """Whether Confirm of the selected entry is enabled, asked again whenever the card is drawn."""
        ...

    def select(self, position: AbsolutePosition) -> None: ...

    def confirm(self) -> None: ...

    def skip(self) -> None: ...

    def ask_delete(self, position: AbsolutePosition) -> Awaitable[None]: ...

    def press(self, key: str) -> None:
        """A key typed in the ml, by the name the browser gives it."""
        ...

    def write(self, entry: JournalEntry) -> None:
        """The entry whole, at each change typed in it."""
        ...


class JournalEntryCard(ui.card):
    """A journal entry as a card, drawn again by the page whenever the walk's selection or list changes.

    It stores nothing: it shows the entry, and what is typed goes straight into it, then to actions.write, the entry
    whole, at each change. Every card has the same parts in the same place: the live values, the ml, the remarks and
    the buttons. Only what is in them differs, by the status of the entry, derived and never stored. What a click or a
    key does is the page's (CardActions):
    - confirmed (its reading_status not in_progress): read only, and Delete (ask_delete). a skipped one greyed out
    - selected: its ml and remarks bound to the entry, its live values to the walk's (live_values), so the pen and
      the typing show by themselves, the live values blinking. Confirm (confirm), enabled while is_confirm_allowed
      says so, and Skip (skip). every key in the ml is passed on (press)
    - unconfirmed: its ml and remarks bound to the entry too, its live values the entry's, as the draft has them.
      Confirm and Skip disabled. a tap anywhere on it selects it (select)
    """

    def __init__(
        self,
        entry: JournalEntry,
        is_selected: bool,
        live_values: dict[str, str],
        actions: CardActions,
    ) -> None:
        super().__init__()
        self._is_confirm_allowed = actions.is_confirm_allowed
        position = entry.get_key()
        self.classes("w-full")
        # each step places its elements in the card, so all of them inside it
        with self:
            self._draw_parts(entry)
            # the space between grows with the card, so the buttons are at its bottom
            ui.space()
            # the buttons last, drawn by each, so they are in the same place on every card
            if not entry.is_in_progress():
                self._show_confirmed(entry, on_delete=lambda: actions.ask_delete(position))
            elif is_selected:
                self._bind_entry(entry, actions.write)
                self._bind_live_values(live_values)
                self._enable_selected(actions.confirm, actions.skip, actions.press)
            else:
                self._bind_entry(entry, actions.write)
                self._show_live_values(entry)
                self._enable_unconfirmed(on_select=lambda: actions.select(position))

    @property
    def is_confirm_allowed(self) -> bool:
        return self._is_confirm_allowed()

    def scroll_into_view(self) -> None:
        """Scrolls the panel until the card is in view, when it is not: Quasar's autofocus focuses without a
        scroll."""
        # - JavaScript: no Python API scrolls to an element
        # - setTimeout: Vue draws the card after its update, which may reach the browser after this
        # - scroll-m-2: its ring in view too, not cut at the panel's edge
        self.classes("scroll-m-2")
        ui.run_javascript(
            f"setTimeout(() => getHtmlElement({self.id})?.scrollIntoView({{block: 'nearest', behavior: 'smooth'}}))"
        )

    def _draw_parts(self, entry: JournalEntry) -> None:
        """The parts every card has, empty: its room and spot, the live values, the ml, the remarks."""
        ui.label(_format_card_title(entry)).classes("text-lg font-bold")
        # side by side, the ml first: the labels in a row, the values in a row under them
        # - each labelled by its name in the entry, as it is written in the draft
        self._live_grid = ui.grid(columns=len(METRICS) + 1).classes("w-full text-center gap-y-0 items-center")
        with self._live_grid:
            for label in ("ml", *METRICS):
                ui.label(label).classes("text-grey-7")
            # text with a mask of digits, not ui.number: a number field takes e, + and -, and reads 4e2 as 400
            # - inputmode: the number pad on a phone
            # - input-class: its text as the live values', its underline the only sign it is typed in
            self._ml = ui.input(placeholder=NOT_FILLED).props(
                f'mask="{"#" * ML_DIGITS}" inputmode=numeric dense hide-bottom-space '
                'input-class="text-center font-mono text-lg"'
            )
            self._values = {metric: ui.label(NOT_FILLED).classes("font-mono text-lg") for metric in METRICS}
        self._remarks = ui.input("remarks (optional)").classes("w-full")
        self._fields = (self._ml, self._remarks)

    def _show_confirmed(self, entry: JournalEntry, on_delete: Callable[[], Any]) -> None:
        """Its values, read only, and Delete."""
        self.classes(CONFIRMED_LOOK)
        self._show_live_values(entry)
        # no mask: the ml as the draft has it, such as 2x set by the review, not cut to its digits
        self._ml.props(remove="mask")
        self._ml.value = entry.ml
        self._remarks.value = entry.remarks
        # read only, not disabled: shown as clearly as when it was typed
        for field in self._fields:
            field.props("readonly")
        self._show_reading(entry.has_reading())
        ui.button("Delete", icon="delete", color="negative", on_click=on_delete).classes("w-full")

    def _bind_entry(self, entry: JournalEntry, on_change: Callable[[JournalEntry], Any]) -> None:
        """Its ml and remarks bound to the unconfirmed entry, and the entry to on_change at each change.

        - on_value_change after bind_value: the binding sets the field first, which is no change
        - the binding sets the entry before on_value_change is called (NiceGUI's BindableProperty)
        """
        # a field emptied is empty text, as in the draft
        self._ml.bind_value(entry, "ml", forward=lambda text: text or "")
        self._remarks.bind_value(entry, "remarks")
        for field in self._fields:
            field.on_value_change(lambda: on_change(entry))

    def _bind_live_values(self, live_values: dict[str, str]) -> None:
        """Its live values bound to the walk's, the pen's for the selected entry."""
        for metric, value in self._values.items():
            value.bind_text_from(live_values, metric, backward=_format_shown_value)

    def _show_live_values(self, entry: JournalEntry) -> None:
        """Its live values as the entry has them."""
        for metric, value in self._values.items():
            value.set_text(_format_shown_value(getattr(entry, metric)))

    def _enable_selected(
        self, on_confirm: Callable[[], Any], on_skip: Callable[[], Any], on_key: Callable[[str], Any]
    ) -> None:
        """Confirm and Skip. Every key in the ml passed on."""
        self.classes(SELECTED_LOOK)
        for value in self._values.values():
            value.classes(STREAMING_LOOK).style(STREAMING_PACE)
        # autofocus: the focus in it whenever the card is drawn, so the ml is typed straight away
        self._ml.props("autofocus")
        # every key in the ml passed on to the page, which does what it knows. what they do is the page's
        # - the ml: a few digits, its cursor hardly needed, and s not taken by its mask
        # - the field still has every key too: a digit typed, an arrow its cursor moved
        # - the remarks keep every key for the text
        # - key: the name the browser gives it, such as PageUp
        self._ml.on("keydown", lambda event: on_key(event.args["key"]), args=["key"])
        confirm, skip = self._draw_confirm_and_skip()
        confirm.on_click(on_confirm)
        confirm.bind_enabled_from(self, "is_confirm_allowed")
        skip.on_click(on_skip)

    def _enable_unconfirmed(self, on_select: Callable[[], Any]) -> None:
        """A tap anywhere on it selects it, in a field too. Confirm and Skip disabled: only the selected entry is
        confirmed."""
        self.classes(UNCONFIRMED_LOOK)
        self.on("click", on_select)
        for button in self._draw_confirm_and_skip():
            button.disable()

    def _draw_confirm_and_skip(self) -> tuple[ui.button, ui.button]:
        """Skip and Confirm side by side, Confirm on the right. Skip: no reading for the spot, its remarks kept."""
        # - no-wrap and flex-1: side by side and the same width on any screen
        with ui.row().classes("w-full no-wrap"):
            skip = ui.button("Skip", icon="skip_next", color="grey").props("outline").classes("flex-1")
            confirm = ui.button("Confirm", icon="check").classes("flex-1")
        return confirm, skip

    def _show_reading(self, has_reading: bool) -> None:
        """An entry without a reading: its live values greyed out and its ml disabled."""
        if not has_reading:
            self._live_grid.classes(GREYED_OUT)
        self._ml.set_enabled(has_reading)


def format_bench_spot_label(position: AbsolutePosition) -> str:
    """The bench and spot of the absolute position as the page names them in a question: T4 Drip Left."""
    _, bench, spot = position
    return f"{_format_bench_label(bench)} {_format_spot_label(spot)}"


def _format_card_title(entry: JournalEntry) -> str:
    """The room, the bench and the spot of the card: [1.30, T4] Drip Left."""
    return f"[{entry.room}, {_format_bench_label(entry.bench)}] {_format_spot_label(entry.spot)}"


def _format_bench_label(bench: str) -> str:
    """The bench as the page shows it: 4 becomes T4."""
    return f"T{bench}"


def _format_spot_label(spot: str) -> str:
    """The spot as the page shows it: drip_left becomes Drip Left."""
    return spot.replace("_", " ").title()


def _format_shown_value(value: str) -> str:
    """A live value as the card shows it: as it is, – while it is empty."""
    return value or NOT_FILLED
