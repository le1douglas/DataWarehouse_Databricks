"""The Quasar classes of a failure's status, one color per status wherever a failure shows: the grid's highlights and
the tooltip's status line."""

from _shared.core.warehouse.draft_check.failure_status import FailureStatus

# a cell's highlight, stronger than a whole row's
CELL_CLASSES = {FailureStatus.FAIL: "bg-red-3", FailureStatus.WARN: "bg-orange-2"}
ROW_CLASSES = {FailureStatus.FAIL: "bg-red-1", FailureStatus.WARN: "bg-orange-1"}
# a status written as text: the highlights' colors, dark enough to read
TEXT_CLASSES = {FailureStatus.FAIL: "text-red-8", FailureStatus.WARN: "text-orange-9"}
