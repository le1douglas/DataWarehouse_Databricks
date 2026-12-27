from _shared.core.warehouse.draft_check.failure_status import FailureStatus

# a cell's highlight, stronger than a whole row's
CELL_CLASSES = {FailureStatus.FAIL: "bg-red-3", FailureStatus.WARN: "bg-orange-2"}
ROW_CLASSES = {FailureStatus.FAIL: "bg-red-1", FailureStatus.WARN: "bg-orange-1"}
# dark enough to read
TEXT_CLASSES = {FailureStatus.FAIL: "text-red-8", FailureStatus.WARN: "text-orange-9"}
