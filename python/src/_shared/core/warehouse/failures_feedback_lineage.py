"""The lineage of a staging value a failure of a row names, from a load's report (load_dataset.read_report): the value
staging judged, traced back to the file's cells it was made from. What lets the grid highlight the cells a person
fixes, not the staging column a test judged.

- one per key of a row failure's fields (.scratch/report-failures/spec.md), the key the staging column, in
  failures_feedback_row.py
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FailuresFeedbackLineage:
    """A staging column of one record, such as absolute_position, traced back to the file's cells it comes from: a
    value object, no behaviour.

    - value: as staging judged it, after the cast. None when staging holds null: empty, n.a, or not castable
    - sent: each file column it comes from → the text the file sent, such as room, bench and spot for
      absolute_position. an empty cell is "", never None. empty for a column made from no file column
    """

    value: Any
    sent: dict[str, str]
