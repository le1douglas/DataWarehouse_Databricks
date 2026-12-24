"""The draft report box of a page that submits a draft: above its grid, why the draft was not sent, its check's
failures of the draft as a whole, or why its load did not start."""

from nicegui import ui

from _shared.core.warehouse.draft_check.failure_status import FailureStatus
from _shared.core.warehouse.draft_check.failures_feedback_draft import FailuresFeedbackDraft

# each status of a failure of the draft as a whole: its icon and its color
_STATUS_ICONS = {
    FailureStatus.FAIL: ("error", "negative"),
    FailureStatus.WARN: ("warning", "warning"),
}


class DraftReportBox(ui.card):
    """A headline, and below it each failure of the draft as a whole.

    - hidden until a check fails or cannot run, or the load does not start: each one shows its own
    - the failures of the rows are the grid's: highlighted there, not listed here
    """

    def __init__(self) -> None:
        super().__init__()
        self.classes("w-full")
        self._failures: list[FailuresFeedbackDraft] = []
        with self:
            with ui.row().classes("items-center"):
                self._icon = ui.icon("", size="md", color="negative")
                self._headline = ui.label().classes("text-lg")
            self._draw_failures()
        self.set_visibility(False)

    def show_failures(self, headline: str, failures: list[FailuresFeedbackDraft]) -> None:
        """A check that failed: the headline, and its failures of the draft as a whole."""
        self._show("cancel", headline, failures)

    def show_problem(self, text: str) -> None:
        """No failures to show: the check could not run, or the load did not start."""
        self._show("cloud_off", text, [])

    def _show(self, icon: str, headline: str, failures: list[FailuresFeedbackDraft]) -> None:
        self._icon.set_name(icon)
        self._headline.set_text(headline)
        self._failures = failures
        self._draw_failures.refresh()
        self.set_visibility(True)

    @ui.refreshable_method
    def _draw_failures(self) -> None:
        for failure in self._failures:
            icon, color = _STATUS_ICONS[failure.status]
            with ui.row().classes("items-center"):
                ui.icon(icon, color=color)
                ui.label(failure.description)
