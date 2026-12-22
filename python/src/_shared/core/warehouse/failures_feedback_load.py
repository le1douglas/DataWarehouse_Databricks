"""A failure of the walk as a whole, from the view ctl_failures__load (load_outcome.py): what the box above the grid
shows.

- one per row of the query (sql/failures_load.sql): a test that judged the load as a whole, such as the row count, so
  no cell to highlight
- in the query's order: error, then fail, warn, skipped
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FailuresFeedbackLoad:
    """A test that judged the whole walk.

    - status: fail, warn, error or skipped. error: a test that could not run, the admin's to look at
    - description: the test's message, meta.description
    """

    status: str
    description: str


def read_failures_feedback_load(rows: list[dict[str, str | None]]) -> list[FailuresFeedbackLoad]:
    """Every failure of the walk as a whole, one per row of the query, in its order. A missing column raises: a query
    not shaped as sql/failures_load.sql."""
    return [FailuresFeedbackLoad(status=row["test_status"], description=row["test_description"]) for row in rows]
