"""The tooltip of a cell of a draft's grid, which its check at Submit failed or warned on: what each test said, what
the draft holds and what staging made of it. One box for every cell, next to the pointer
(failure_tooltip.vue).

- a tooltip per key, its failures built in Python as NiceGUI elements: tooltip.add_failures(key, failures)
- the grid names each cell's key in its context, tooltipKeys: {grid row id: {column: key}}. a cell without one
  shows none
- several cells can name the same key: their tooltip is built once
- every tooltip is in the page from the start: the browser only switches between them, no round trip on hover

What a tooltip shows:
- a block per failure, a line between two: ⚠ and its status in its color, the test's message, then a grid per
  staging column it names
- the grid: a column per draft column the staging column comes from, its name over the text the draft sent, then →,
  then the staging column over the value staging judged. a staging column from one draft column of its own name
  alone, over its value
- every staging column of a failure, not only the cell's: absolute_position names room, bench and spot together
- a value no text stands for in italics: null, and an empty text as empty. a text "null" upright, as any text
- a whole row's failure: its status and message only, it names no column
"""

from typing import Any

from nicegui import ui

from _shared.core.warehouse.draft_check.failures_feedback_lineage import FailuresFeedbackLineage
from _shared.core.warehouse.draft_check.failures_feedback_row import FailuresFeedbackRow
from _shared.ui.draft_grid.failure_status_classes import TEXT_CLASSES

# the lines of a grid: under its names, and between two draft columns. the text's own color, faded, so they show
# on the tooltip's background in light and dark mode
_LINE = "1px solid color-mix(in srgb, currentColor 40%, transparent)"


class FailureTooltip(ui.element, component="failure_tooltip.vue"):
    """The box, empty until add_failures. A grid shows it through grid_handlers."""

    def grid_handlers(self) -> dict:
        """The grid's options that show the hovered cell's tooltip.

        - getElement: NiceGUI's, the Vue component of this element in the browser
        """
        return {
            ":onCellMouseOver": f"params => getElement({self.id}).show(params)",
            ":onCellMouseOut": f"params => getElement({self.id}).hide()",
        }

    def add_failures(self, key: str, failures: list[FailuresFeedbackRow]) -> None:
        """The tooltip of key, from every failure on its cells, in the order given: a named slot of the box."""
        with self.add_slot(key), ui.column().classes("gap-2"):
            for place, failure in enumerate(failures):
                if place:
                    ui.separator()
                _build_failure(failure)

    def clear_contents(self) -> None:
        """Every tooltip gone, its elements and its slot."""
        self.clear()
        self.slots = {"default": self.default_slot}
        self.update()


def _build_failure(failure: FailuresFeedbackRow) -> None:
    """⚠ and the test's status, its message, then a grid per staging column."""
    with ui.column().classes("gap-1"):
        ui.label(f"⚠ {failure.status}").classes(f"font-medium {TEXT_CLASSES[failure.status]}")
        ui.label(failure.description)
        for column, lineage in failure.fields.items():
            _build_lineage(column, lineage)


def _build_lineage(staging_column: str, lineage: FailuresFeedbackLineage) -> None:
    """spot | room → absolute_position over their values. the staging column alone without draft columns, or when
    it comes from one draft column of its own name."""
    sent = list(lineage.sent.items())
    if [draft_column for draft_column, _ in sent] == [staging_column]:
        sent = []
    # the draft columns, →, the staging column
    columns = len(sent) + 2 if sent else 1
    with ui.grid(columns=" ".join(["auto"] * columns)).classes("gap-0 mt-1"):
        # the names
        for place, (draft_column, _) in enumerate(sent):
            _build_name(draft_column, has_line_right=place < len(sent) - 1)
        if sent:
            ui.label("→").classes("px-2")
        _build_name(staging_column)
        # the values
        for place, (_, text) in enumerate(sent):
            _build_value(text, has_line_right=place < len(sent) - 1)
        if sent:
            ui.label()
        _build_value(lineage.value)


def _build_name(column: str, *, has_line_right: bool = False) -> None:
    """A column's name in the grid, with the line under it."""
    name = ui.label(column).classes("px-2 font-medium").style(f"border-bottom: {_LINE}")
    if has_line_right:
        name.style(f"border-right: {_LINE}")


def _build_value(value: Any, *, has_line_right: bool = False) -> None:
    """A value of the grid: a text as it is, a number as it is, null and an empty text in italics."""
    if value is None:
        cell = ui.label("null").classes("italic")
    elif value == "":
        cell = ui.label("empty").classes("italic")
    else:
        cell = ui.label(str(value))
    cell.classes("px-2")
    if has_line_right:
        cell.style(f"border-right: {_LINE}")
