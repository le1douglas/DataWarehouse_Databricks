"""A failure of the file as a whole, from a load's report (load_dataset.read_report): what the box above the grid shows.

- one per element of the report's failures_load (.scratch/report-failures/spec.md): a test that judged the load as a
  whole, such as the row count, so no cell to highlight
- in the report's order: error, then fail, warn, skipped
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FailuresFeedbackLoad:
    """A test that judged the whole file.

    - status: fail, warn, error or skipped. error: a test that could not run, the admin's to look at
    - description: the test's message, meta.description
    """

    status: str
    description: str


def read_failures_feedback_load(report: dict) -> list[FailuresFeedbackLoad]:
    """Every failure of the file as a whole in the report, in its order. A missing key raises: a report not shaped as
    the spec."""
    return [
        FailuresFeedbackLoad(status=failure["status"], description=failure["description"])
        for failure in report["failures_load"]
    ]
