from collections.abc import Callable

from nicegui import events, ui

from _shared.core.draft import Draft
from _shared.core.draft_row import DraftRow
from _shared.core.lakebase.lakebase_connection import DatabaseError
from _shared.core.warehouse.draft_check.failures_feedback_cell import (
    read_failures_feedback_cells,
    read_whole_row_statuses,
)
from _shared.core.warehouse.draft_check.failures_feedback_row import FailuresFeedbackRow
from _shared.ui.draft_grid.failure_status_classes import CELL_CLASSES, ROW_CLASSES
from _shared.ui.draft_grid.failure_tooltip import FailureTooltip

# the text typed → the text written, or None to refuse it and put the cell back
type CellInput = Callable[[str], str | None]


def keep_as_typed(text: str) -> str:
    return text


class DraftGrid[Row: DraftRow](ui.aggrid):
    """Never sorted, and the draft's rows never added or moved: a row's grid row id, its place, is its record_index."""

    def __init__(self, draft: Draft[Row], read_cell_input: CellInput = keep_as_typed) -> None:
        self._draft = draft
        self._read_cell_input = read_cell_input
        self._tooltip = FailureTooltip()
        super().__init__(
            {
                "columnDefs": [_define_column(column, draft.ROW.get_value_columns()) for column in draft.get_columns()],
                "rowData": draft.read_rows(),
                "defaultColDef": {
                    "sortable": False,
                    "flex": 1,
                    ":cellClass": "params => params.context.cellClasses[params.node.id]?.[params.colDef.field]",
                    # a cell emptied, by the Delete key too: an empty string, as in the draft, not AG Grid's null
                    ":valueParser": "params => params.newValue ?? ''",
                },
                ":getRowClass": "params => params.context.rowClasses[params.node.id]",
                "context": _make_context({}, {}, {}),
                **self._tooltip.grid_handlers(),
                "stopEditingWhenCellsLoseFocus": True,
                "suppressMovableColumns": True,
            }
        )
        self.on("cellValueChanged", self._write_value)

    def show_failures(self, failures: list[FailuresFeedbackRow]) -> None:
        """Drawn again from the draft, not from rowData, which is the draft as the page was drawn."""
        rows = self._draft.read_rows()
        row_classes = {str(number): ROW_CLASSES[status] for number, status in read_whole_row_statuses(failures).items()}
        cell_classes: dict[str, dict[str, str]] = {}
        tooltip_keys: dict[str, dict[str, str]] = {}
        tooltips: list[list[FailuresFeedbackRow]] = []
        for cell in read_failures_feedback_cells(failures, self._draft.get_columns()):
            grid_row_id = str(cell.record_index)
            if cell.status is not None:
                cell_classes.setdefault(grid_row_id, {})[cell.column] = CELL_CLASSES[cell.status]
            if cell.failures not in tooltips:
                tooltips.append(cell.failures)
            tooltip_keys.setdefault(grid_row_id, {})[cell.column] = str(tooltips.index(cell.failures))
        self._tooltip.clear_contents()
        for key, tooltip_failures in enumerate(tooltips):
            self._tooltip.add_failures(str(key), tooltip_failures)
        self.options["rowData"] = rows
        self.options["context"] = _make_context(cell_classes, row_classes, tooltip_keys)
        self.update()

    def _write_value(self, event: events.GenericEventArguments) -> None:
        data = event.args["data"]
        grid_row_id = event.args["rowId"]
        column = event.args["colId"]
        typed = event.args["newValue"]
        value = self._read_cell_input(typed)
        # setData, not setDataValue: no cellValueChanged, so nothing written again
        if value is None:
            self.run_row_method(grid_row_id, "setData", data | {column: event.args["oldValue"]})
            return
        try:
            row = self._draft.read_row(self._draft.ROW(**data).get_key())
            setattr(row, column, value)
            self._draft.write_row(row)
        except (DatabaseError, ValueError) as error:
            ui.notify(f"Not written: {error}", type="negative")
            return
        self.run_row_method(grid_row_id, "setData", row)


def _make_context(
    cell_classes: dict[str, dict[str, str]], row_classes: dict[str, str], tooltip_keys: dict[str, dict[str, str]]
) -> dict:
    return {"cellClasses": cell_classes, "rowClasses": row_classes, "tooltipKeys": tooltip_keys}


def _define_column(column: str, value_columns: tuple[str, ...]) -> dict:
    if column in value_columns:
        return {"field": column, "headerName": column, "editable": True}
    return {"field": column, "headerName": column, "editable": False, "cellStyle": {"opacity": "0.5"}}
