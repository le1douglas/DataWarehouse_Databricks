"""A failure of one row of the file, from a load's report (load_dataset.read_report): what the grid highlights.

- one per test that failed or warned on a record: the report's failures_rows (.scratch/report-failures/spec.md),
  one element per record with its failures inside, flattened, each failure with its record's load_record_number
- in the report's order: by load_record_number, fail before warn within one
"""

from dataclasses import dataclass

from _shared.core.warehouse.failures_feedback_lineage import FailuresFeedbackLineage


@dataclass(frozen=True)
class FailuresFeedbackRow:
    """A test that failed or warned on one row of the file.

    - load_record_number: the row's place in the file, 0 for the first row after the header
    - status: fail or warn
    - description: the test's message, meta.description
    - fields: each staging column the test names → its lineage, its value and the file's cells it comes from
      (FailuresFeedbackLineage). None: the test names no column, the whole row is highlighted
    """

    load_record_number: int
    status: str
    description: str
    fields: dict[str, FailuresFeedbackLineage] | None

    def is_whole_row(self) -> bool:
        """The test names no column: the whole row is highlighted, not a cell."""
        return self.fields is None

    def get_cells(self) -> tuple[str, ...]:
        """The file columns to highlight: the cells every lineage comes from, each once. empty for a whole row"""
        cells = {}
        for lineage in (self.fields or {}).values():
            cells.update(dict.fromkeys(lineage.sent))
        return tuple(cells)


def read_failures_feedback_rows(report: dict) -> list[FailuresFeedbackRow]:
    """Every failure of a row in the report, one per test and record, in its order. A missing key raises: a report not
    shaped as the spec."""
    return [
        FailuresFeedbackRow(
            load_record_number=record["load_record_number"],
            status=failure["status"],
            description=failure["description"],
            fields=_read_fields(failure["fields"]),
        )
        for record in report["failures_rows"]
        for failure in record["failures"]
    ]


def _read_fields(fields: dict | None) -> dict[str, FailuresFeedbackLineage] | None:
    if fields is None:
        return None
    return {
        column: FailuresFeedbackLineage(value=lineage["value"], sent=lineage["sent"])
        for column, lineage in fields.items()
    }
