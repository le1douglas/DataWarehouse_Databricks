"""A failure of one row of the walk, from the view ctl_failures__rows (load_outcome.py): what the grid highlights.

- one per row of the query (sql/failures_rows.sql): a test that failed or warned on a record, with its record_index
- in the query's order: by record_index, fail before warn within one
"""

import json
from dataclasses import dataclass

from _shared.core.warehouse.failures_feedback_lineage import FailuresFeedbackLineage


@dataclass(frozen=True)
class FailuresFeedbackRow:
    """A test that failed or warned on one row of the walk.

    - record_index: the row's place in the draft, 0 for the first, as the draft sent it
    - status: fail or warn
    - description: the test's message, meta.description
    - fields: each staging column the test names → its lineage, its value and the walk's cells it comes from
      (FailuresFeedbackLineage). None: the test names no column, the whole row is highlighted
    """

    record_index: int
    status: str
    description: str
    fields: dict[str, FailuresFeedbackLineage] | None

    def is_whole_row(self) -> bool:
        """The test names no column: the whole row is highlighted, not a cell."""
        return self.fields is None

    def get_cells(self) -> tuple[str, ...]:
        """The walk columns to highlight: the cells every lineage comes from, each once. empty for a whole row"""
        cells = {}
        for lineage in (self.fields or {}).values():
            cells.update(dict.fromkeys(lineage.sent))
        return tuple(cells)


def read_failures_feedback_rows(rows: list[dict[str, str | None]]) -> list[FailuresFeedbackRow]:
    """Every failure of a row, one per row of the query, in its order.

    - KeyError: a missing column, or a column the field names that the failing row or field_sources does not have. a
      query not shaped as sql/failures_rows.sql
    - ValueError: a json that does not parse, or a record_index that is not a number. TypeError: no record_index, as
      a file's row, which no web app sends
    """
    return [
        FailuresFeedbackRow(
            record_index=int(row["record_index"]),
            status=row["test_status"],
            description=row["test_description"],
            fields=_read_fields(row["field"], row["field_sources"], row["failing_row"]),
        )
        for row in rows
    ]


def _read_fields(
    field: str | None, field_sources: str | None, failing_row: str | None
) -> dict[str, FailuresFeedbackLineage] | None:
    """Each staging column the field names → its value in the failing row and the walk's cells it comes from. None for
    a field naming no column.

    - field: one column, or several joined by ", ". a test's columns are plain names, so the split is exact
    - strict: a column missing from the failing row raises, so a null value is always a real null
    """
    if field is None:
        return None
    values = json.loads(failing_row or "{}")
    sources = json.loads(field_sources or "{}")
    return {column: FailuresFeedbackLineage(value=values[column], sent=sources[column]) for column in field.split(", ")}
