"""A failure of one row of the draft, from its check at Submit (draft_check.py): what the grid highlights.

- one per test and row the test returned, by the row's record_index, the row_id staging gives a draft's row
"""

from dataclasses import dataclass

from _shared.core.warehouse.draft_check.failure_status import FailureStatus
from _shared.core.warehouse.draft_check.failures_feedback_lineage import FailuresFeedbackLineage


@dataclass(frozen=True)
class FailuresFeedbackRow:
    """A test that failed or warned on one row of the draft.

    - record_index: the row's place in the draft, 0 for the first
    - status: fail, a test of severity error, or warn
    - description: the test's message, meta.description
    - fields: each staging column the test names → its lineage, its value and the draft's cells it comes from
      (FailuresFeedbackLineage). empty: the test names no column
    """

    record_index: int
    status: FailureStatus
    description: str
    fields: dict[str, FailuresFeedbackLineage]

    def is_whole_row(self) -> bool:
        """No draft cell to highlight, as the test names no column or only ones made from no draft column, such as
        row_id: the whole row is highlighted."""
        return not self.get_cells()

    def get_cells(self) -> tuple[str, ...]:
        """The draft columns to highlight: the cells every lineage comes from, each once. empty for a whole row"""
        cells = {}
        for lineage in self.fields.values():
            cells.update(dict.fromkeys(lineage.sent))
        return tuple(cells)
