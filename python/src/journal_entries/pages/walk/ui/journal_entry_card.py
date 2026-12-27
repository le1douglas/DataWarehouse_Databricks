from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from nicegui import ui

from journal_entries.core.journal_entry.journal_entry import METRICS, ML_DIGITS, AbsolutePosition, JournalEntry, Metric

# n.a, not taken, is shown as it is
NOT_FILLED = "–"
CONFIRMED_LOOK = "bg-green-1"
SELECTED_LOOK = "ring-4 ring-blue-500"
# the selected entry's live values, as the pen streams them
STREAMING_LOOK = "animate-pulse"
# half of Tailwind's 2s. inline: it always wins over the class's own
STREAMING_PACE = "animation-duration: 1s"
UNCONFIRMED_LOOK = "cursor-pointer"
# they are written n.a
GREYED_OUT = "opacity-30"


class CardActions(Protocol):
    def is_confirm_allowed(self) -> bool: ...

    def select(self, position: AbsolutePosition) -> None: ...

    def confirm(self) -> None: ...

    def skip(self) -> None: ...

    def ask_delete(self, position: AbsolutePosition) -> Awaitable[None]: ...

    def press(self, key: str) -> None: ...

    def write(self, entry: JournalEntry) -> None: ...


class JournalEntryCard(ui.card):
    """It stores nothing: what is typed goes straight into the entry, then to actions.write. Every card has the same
    parts in the same place: only what is in them differs, by the entry's status."""

    def __init__(
        self,
        entry: JournalEntry,
        is_selected: bool,
        live_values: dict[Metric, str],
        actions: CardActions,
    ) -> None:
        super().__init__()
        self._is_confirm_allowed = actions.is_confirm_allowed
        position = entry.get_key()
        self.classes("w-full")
        with self:
            self._draw_parts(entry)
            # grows with the card, so the buttons are at its bottom
            ui.space()
            # the buttons last, so they are in the same place on every card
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
        """Quasar's autofocus focuses without a scroll."""
        # no Python API scrolls to an element
        # setTimeout: Vue draws the card after its update, which may reach the browser after this
        # scroll-m-2: its ring in view too, not cut at the panel's edge
        self.classes("scroll-m-2")
        ui.run_javascript(
            f"setTimeout(() => getHtmlElement({self.id})?.scrollIntoView({{block: 'nearest', behavior: 'smooth'}}))"
        )

    def _draw_parts(self, entry: JournalEntry) -> None:
        ui.label(_format_card_title(entry)).classes("text-lg font-bold")
        # side by side, the ml first: the labels in a row, the values in a row under them
        self._live_grid = ui.grid(columns=len(METRICS) + 1).classes("w-full text-center gap-y-0 items-center")
        with self._live_grid:
            for label in ("ml", *METRICS):
                ui.label(label).classes("text-grey-7")
            # text with a mask, not ui.number: a number field takes e, + and -, and reads 4e2 as 400
            self._ml = ui.input(placeholder=NOT_FILLED).props(
                f'mask="{"#" * ML_DIGITS}" inputmode=numeric dense hide-bottom-space '
                'input-class="text-center font-mono text-lg"'
            )
            self._values = {metric: ui.label(NOT_FILLED).classes("font-mono text-lg") for metric in METRICS}
        self._remarks = ui.input("remarks (optional)").classes("w-full")
        self._fields = (self._ml, self._remarks)

    def _show_confirmed(self, entry: JournalEntry, on_delete: Callable[[], Any]) -> None:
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
        """on_value_change after bind_value: the binding sets the field first, which is no change."""
        # a field emptied is empty text, as in the draft
        self._ml.bind_value(entry, "ml", forward=lambda text: text or "")
        self._remarks.bind_value(entry, "remarks")
        for field in self._fields:
            field.on_value_change(lambda: on_change(entry))

    def _bind_live_values(self, live_values: dict[Metric, str]) -> None:
        for metric, value in self._values.items():
            value.bind_text_from(live_values, metric, backward=_format_shown_value)

    def _show_live_values(self, entry: JournalEntry) -> None:
        for metric, value in self._values.items():
            value.set_text(_format_shown_value(getattr(entry, metric)))

    def _enable_selected(
        self, on_confirm: Callable[[], Any], on_skip: Callable[[], Any], on_key: Callable[[str], Any]
    ) -> None:
        self.classes(SELECTED_LOOK)
        for value in self._values.values():
            value.classes(STREAMING_LOOK).style(STREAMING_PACE)
        # autofocus: the ml is typed straight away
        self._ml.props("autofocus")
        # every key in the ml passed on to the page: its cursor is hardly needed, and s is not taken by its mask
        self._ml.on("keydown", lambda event: on_key(event.args["key"]), args=["key"])
        confirm, skip = self._draw_confirm_and_skip()
        confirm.on_click(on_confirm)
        confirm.bind_enabled_from(self, "is_confirm_allowed")
        skip.on_click(on_skip)

    def _enable_unconfirmed(self, on_select: Callable[[], Any]) -> None:
        self.classes(UNCONFIRMED_LOOK)
        self.on("click", on_select)
        for button in self._draw_confirm_and_skip():
            button.disable()

    def _draw_confirm_and_skip(self) -> tuple[ui.button, ui.button]:
        # no-wrap and flex-1: side by side and the same width on any screen
        with ui.row().classes("w-full no-wrap"):
            skip = ui.button("Skip", icon="skip_next", color="grey").props("outline").classes("flex-1")
            confirm = ui.button("Confirm", icon="check").classes("flex-1")
        return confirm, skip

    def _show_reading(self, has_reading: bool) -> None:
        if not has_reading:
            self._live_grid.classes(GREYED_OUT)
        self._ml.set_enabled(has_reading)


def format_bench_spot_label(position: AbsolutePosition) -> str:
    """T4 Drip Left."""
    _, bench, spot = position
    return f"{_format_bench_label(bench)} {_format_spot_label(spot)}"


def _format_card_title(entry: JournalEntry) -> str:
    """[1.30, T4] Drip Left."""
    return f"[{entry.room}, {_format_bench_label(entry.bench)}] {_format_spot_label(entry.spot)}"


def _format_bench_label(bench: str) -> str:
    return f"T{bench}"


def _format_spot_label(spot: str) -> str:
    return spot.replace("_", " ").title()


def _format_shown_value(value: str) -> str:
    return value or NOT_FILLED
