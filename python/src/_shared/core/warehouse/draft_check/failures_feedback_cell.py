"""The failures of the rows of a draft (failures_feedback_row.py) by the cell of the draft they are on: which cell shows
which failures, and which status highlights it. What a grid of the draft needs, nothing of how it draws it.

- fail before warn, then the query's order: a cell's or a row's first failure is a fail's when it has one
- a failure naming cells: on each of them, and the first one on a cell highlights it
- a whole row's failure: on every cell of its row, and the first one on a row highlights the row
"""

from dataclasses import dataclass

from _shared.core.warehouse.draft_check.failure_status import FailureStatus
from _shared.core.warehouse.draft_check.failures_feedback_row import FailuresFeedbackRow


@dataclass(frozen=True)
class FailuresFeedbackCell:
    """One cell of the draft with a failure on it.

    - record_index: the row's place in the draft, 0 for the first
    - column: the draft's column
    - status: of the first failure naming the cell, which highlights it. None: only whole rows' failures are on it,
      the row's highlight is its own
    - failures: every failure on it, fail first: its own and its whole row's
    """

    record_index: int
    column: str
    status: FailureStatus | None
    failures: list[FailuresFeedbackRow]


def read_failures_feedback_cells(
    failures: list[FailuresFeedbackRow], columns: tuple[str, ...]
) -> list[FailuresFeedbackCell]:
    """Every cell with a failure on it, columns the draft's every column, which a whole row's failure is on."""
    statuses: dict[tuple[int, str], FailureStatus | None] = {}
    cell_failures: dict[tuple[int, str], list[FailuresFeedbackRow]] = {}
    for failure in _sort_fail_first(failures):
        cells = columns if failure.is_whole_row() else failure.get_cells()
        for column in cells:
            cell = (failure.record_index, column)
            statuses.setdefault(cell, None)
            if not failure.is_whole_row() and statuses[cell] is None:
                statuses[cell] = failure.status
            cell_failures.setdefault(cell, []).append(failure)
    return [
        FailuresFeedbackCell(record_index=index, column=column, status=statuses[index, column], failures=found)
        for (index, column), found in cell_failures.items()
    ]


def read_whole_row_statuses(failures: list[FailuresFeedbackRow]) -> dict[int, FailureStatus]:
    """The status that highlights each row with a whole row's failure, by record_index: its first one's."""
    statuses: dict[int, FailureStatus] = {}
    for failure in _sort_fail_first(failures):
        if failure.is_whole_row():
            statuses.setdefault(failure.record_index, failure.status)
    return statuses


def _sort_fail_first(failures: list[FailuresFeedbackRow]) -> list[FailuresFeedbackRow]:
    """Fail before warn, the given order otherwise."""
    return sorted(failures, key=lambda failure: failure.status != FailureStatus.FAIL)
