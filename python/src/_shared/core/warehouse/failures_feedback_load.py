"""A failure of the draft as a whole, from its check at Submit (draft_check.py): what the box above the grid shows.

- a test whose rows name no row of the draft, such as the row count, so no cell to highlight
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FailuresFeedbackLoad:
    """A test that judged the whole draft.

    - status: fail, a test of severity error, or warn
    - description: the test's message, meta.description
    """

    status: str
    description: str
