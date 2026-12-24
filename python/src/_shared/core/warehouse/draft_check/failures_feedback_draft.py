"""A failure of the draft as a whole, from its check at Submit (draft_check.py): what the box above the grid shows.

- a test whose rows name no row of the draft, such as the row count, so no cell to highlight
"""

from dataclasses import dataclass

from _shared.core.warehouse.draft_check.failure_status import FailureStatus


@dataclass(frozen=True)
class FailuresFeedbackDraft:
    """A test that judged the whole draft.

    - status: fail, a test of severity error, or warn
    - description: the test's message, meta.description
    """

    status: FailureStatus
    description: str
