"""Fail before warn, then the query's order: a cell's or a row's first failure highlights it."""

from dataclasses import dataclass

from _shared.core.warehouse.draft_check.failure_status import FailureStatus
from _shared.core.warehouse.draft_check.failures_feedback_row import FailuresFeedbackRow


@dataclass(frozen=True)
class FailuresFeedbackCell:
    """status: None when only whole rows' failures are on it, as the row's highlight is its own."""

    record_index: int
    column: str
    status: FailureStatus | None
    failures: list[FailuresFeedbackRow]


def read_failures_feedback_cells(
    failures: list[FailuresFeedbackRow], columns: tuple[str, ...]
) -> list[FailuresFeedbackCell]:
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
    statuses: dict[int, FailureStatus] = {}
    for failure in _sort_fail_first(failures):
        if failure.is_whole_row():
            statuses.setdefault(failure.record_index, failure.status)
    return statuses


def _sort_fail_first(failures: list[FailuresFeedbackRow]) -> list[FailuresFeedbackRow]:
    return sorted(failures, key=lambda failure: failure.status != FailureStatus.FAIL)
