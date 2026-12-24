"""The lineage of a staging value a failure of a row names (draft_check.py): the value staging judged, traced back to
the draft's cells it was made from. What lets the grid highlight the cells a person fixes, not the staging column a test
judged.

- one per staging column the failure's test names, in failures_feedback_row.py: its value from the row the test
  returned, its cells from dbt's column lineage of staging (compiled_draft_tests.py), their texts from the draft
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FailuresFeedbackLineage:
    """A staging column of one row, such as absolute_position, traced back to the draft's cells it comes from: a value
    object, no behaviour.

    - value: as staging judged it, after the cast. None when staging holds null: empty, n.a, or not castable
    - sent: each draft column it comes from → its text in the draft, such as room, bench and spot for
      absolute_position. an empty cell is "", never None. empty for a column made from no draft column, such as row_id
    """

    value: Any
    sent: dict[str, str]
