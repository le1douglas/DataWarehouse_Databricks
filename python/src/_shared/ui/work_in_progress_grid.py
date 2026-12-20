"""The grid of a web app's work-in-progress csv: every row of the draft, each value edited in place, and the failures of
the load of its submission highlighted. What differs per dataset is an argument, such as what a cell takes
(read_cell_input), never a subclass."""

from collections.abc import Callable

from nicegui import events, ui

from _shared.core.database.lakebase import DatabaseError
from _shared.core.warehouse.databricks_api import DatabricksApiError
from _shared.core.warehouse.failures_feedback_cell import read_failures_feedback_cells, read_whole_row_statuses
from _shared.core.warehouse.failures_feedback_row import FailuresFeedbackRow
from _shared.core.warehouse.load_outcome import LoadOutcome
from _shared.core.work_in_progress_csv import WorkInProgressCsv
from _shared.core.work_in_progress_row import WorkInProgressRow
from _shared.ui.failure_status_classes import CELL_CLASSES, ROW_CLASSES
from _shared.ui.failure_tooltip import FailureTooltip

# what a cell takes: the text typed → the text written to the draft, or None to refuse it, the cell put back
type CellInput = Callable[[str], str | None]


def keep_as_typed(text: str) -> str:
    """A cell's text written as it is typed: the default CellInput."""
    return text


class WorkInProgressGrid(ui.aggrid):
    """One line per row of the draft, in its order, every column of the csv in its order, every value as text: a
    faithful picture of the csv. Its rows go to the browser as the row objects they are, rowData.

    - not sorted, columns not moved: the draft's order
    - a row's grid row id, AG Grid's name for it, not the warehouse's row_id: its place in the draft, from 0, AG
      Grid's own when it has no getRowId, the same as the csv's record_index. the draft's rows never added, removed or
      moved, so the place is enough
    - the headers the csv's names, not AG Grid's capitalized ones: the names the failure tooltip uses
    - every column in the width, sharing it
    - a row's values edited (ROW.get_value_columns), the others greyed out: its key, reading_status and date_time
    - each edit written to the draft at once, object-first: the row of its key read, its field set, the row written
      and shown again as written. the column's name as text, as AG Grid sends it, stays here: no dataset's code sees
      it. nothing checked, staging judges it: a cell takes only what read_cell_input lets through, as it gives it.
      a convenience for the person typing, such as a decimal separator, not a check of the data
    - the draft read when the page is drawn, and again when failures are shown: a change made in another tab shows
      then, or on a reload
    - the failures of a load: each cell its test names highlighted, or the whole row when it names none, each cell's
      failures in its tooltip (FailureTooltip). AG Grid's context holds them, by grid row id, read by cellClass,
      getRowClass and FailureTooltip
    """

    def __init__(self, draft: WorkInProgressCsv[WorkInProgressRow], read_cell_input: CellInput = keep_as_typed) -> None:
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
                    # a cell emptied, by the Delete key too: an empty string, as in the csv, not AG Grid's null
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

    def show_outcome(self, outcome: LoadOutcome) -> None:
        """A load's end on the cells: published, every highlight gone; not published, its failures of the rows. No
        report: the grid as it was."""
        if outcome.is_published:
            self.show_failures([])
        elif outcome.is_reported:
            self.show_failures(outcome.failures_rows)

    def show_failures(self, failures: list[FailuresFeedbackRow]) -> None:
        """Highlights the failures of the load of the submission, the ones before gone, the grid drawn again from the
        draft. None: every highlight gone.

        - which cell and which row shows which failures, in which status: FailuresFeedbackCell's
        - the submission is the draft moved: a failure's record_index is its row in the draft, its grid row id
        - cells with the same failures share one tooltip: its key, their place among the tooltips
        - drawn again from the draft, not from rowData: the grid's rowData is the draft as the page was drawn, without
          the edits since
        """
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
        """Writes the value typed to its row of the draft, then shows the row as written, such as GroSens' 2,5 as 2.5.

        - the browser sends the row as JSON: the grid turns it into the row object, for its key
        - the row of the key read from the draft, the value set in it as read_cell_input gives it, the row written
        - a cell emptied is an empty string: the grid's valueParser
        - refused by read_cell_input (None): the cell put back as it was, nothing written
        """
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
        except (DatabaseError, DatabricksApiError, ValueError) as error:
            ui.notify(f"Not written: {error}", type="negative")
            return
        self.run_row_method(grid_row_id, "setData", row)


def _make_context(
    cell_classes: dict[str, dict[str, str]], row_classes: dict[str, str], tooltip_keys: dict[str, dict[str, str]]
) -> dict:
    """AG Grid's context, the failures highlighted, by grid row id: each cell's class, each whole row's, the key of each
    cell's tooltip in the FailureTooltip. Empty: none."""
    return {"cellClasses": cell_classes, "rowClasses": row_classes, "tooltipKeys": tooltip_keys}


def _define_column(column: str, value_columns: tuple[str, ...]) -> dict:
    """The column of the grid, under the csv's name: edited when it holds a row's values, greyed out when not."""
    if column in value_columns:
        return {"field": column, "headerName": column, "editable": True}
    return {"field": column, "headerName": column, "editable": False, "cellStyle": {"opacity": "0.5"}}
