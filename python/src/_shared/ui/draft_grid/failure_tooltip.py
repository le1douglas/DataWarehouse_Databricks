"""Every tooltip is in the page from the start: the browser only switches between them, no round trip on hover."""

from typing import Any

from nicegui import ui

from _shared.core.warehouse.draft_check.failures_feedback_lineage import FailuresFeedbackLineage
from _shared.core.warehouse.draft_check.failures_feedback_row import FailuresFeedbackRow
from _shared.ui.draft_grid.failure_status_classes import TEXT_CLASSES

# the text's own color, faded, so the lines show in light and dark mode
_LINE = "1px solid color-mix(in srgb, currentColor 40%, transparent)"


class FailureTooltip(ui.element, component="failure_tooltip.vue"):
    def grid_handlers(self) -> dict:
        """getElement: NiceGUI's, the Vue component of this element in the browser."""
        return {
            ":onCellMouseOver": f"params => getElement({self.id}).show(params)",
            ":onCellMouseOut": f"params => getElement({self.id}).hide()",
        }

    def add_failures(self, key: str, failures: list[FailuresFeedbackRow]) -> None:
        with self.add_slot(key), ui.column().classes("gap-2"):
            for place, failure in enumerate(failures):
                if place:
                    ui.separator()
                _build_failure(failure)

    def clear_contents(self) -> None:
        self.clear()
        self.slots = {"default": self.default_slot}
        self.update()


def _build_failure(failure: FailuresFeedbackRow) -> None:
    with ui.column().classes("gap-1"):
        ui.label(f"⚠ {failure.status}").classes(f"font-medium {TEXT_CLASSES[failure.status]}")
        ui.label(failure.description)
        for column, lineage in failure.fields.items():
            _build_lineage(column, lineage)


def _build_lineage(staging_column: str, lineage: FailuresFeedbackLineage) -> None:
    """spot | room → absolute_position over their values. The staging column alone when it comes from one draft
    column of its own name."""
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
    name = ui.label(column).classes("px-2 font-medium").style(f"border-bottom: {_LINE}")
    if has_line_right:
        name.style(f"border-right: {_LINE}")


def _build_value(value: Any, *, has_line_right: bool = False) -> None:
    if value is None:
        cell = ui.label("null").classes("italic")
    elif value == "":
        cell = ui.label("empty").classes("italic")
    else:
        cell = ui.label(str(value))
    cell.classes("px-2")
    if has_line_right:
        cell.style(f"border-right: {_LINE}")
