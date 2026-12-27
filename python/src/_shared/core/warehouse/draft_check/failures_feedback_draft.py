from dataclasses import dataclass

from _shared.core.warehouse.draft_check.failure_status import FailureStatus


@dataclass(frozen=True)
class FailuresFeedbackDraft:
    status: FailureStatus
    description: str
