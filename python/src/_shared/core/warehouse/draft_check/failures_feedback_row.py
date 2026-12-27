from dataclasses import dataclass

from _shared.core.warehouse.draft_check.failure_status import FailureStatus
from _shared.core.warehouse.draft_check.failures_feedback_lineage import FailuresFeedbackLineage


@dataclass(frozen=True)
class FailuresFeedbackRow:
    record_index: int
    status: FailureStatus
    description: str
    fields: dict[str, FailuresFeedbackLineage]

    def is_whole_row(self) -> bool:
        """The test names no column, or only ones made from no draft column, such as row_id."""
        return not self.get_cells()

    def get_cells(self) -> tuple[str, ...]:
        cells = {}
        for lineage in self.fields.values():
            cells.update(dict.fromkeys(lineage.sent))
        return tuple(cells)
