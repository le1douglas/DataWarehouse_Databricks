"""The lineage of a staging value a failure of a row names, from the view ctl_failures__rows (load_outcome.py): the
value staging judged, traced back to the walk's cells it was made from. What lets the grid highlight the cells a person
fixes, not the staging column a test judged.

- one per column the failure's field names, in failures_feedback_row.py: its value from the row's failing_row, its
  cells from field_sources, dbt's column lineage of staging
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FailuresFeedbackLineage:
    """A staging column of one record, such as absolute_position, traced back to the walk's cells it comes from: a
    value object, no behaviour.

    - value: as staging judged it, after the cast. None when staging holds null: empty, n.a, or not castable
    - sent: each walk column it comes from → the text the walk sent, such as room, bench and spot for
      absolute_position. an empty cell is "", never None. empty for a column made from no walk column
    """

    value: Any
    sent: dict[str, str]
