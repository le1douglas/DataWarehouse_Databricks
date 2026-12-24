from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FailuresFeedbackLineage:
    """value: None when staging holds null: empty, n.a, or not castable. sent: an empty cell is "", never None."""

    value: Any
    sent: dict[str, str]
