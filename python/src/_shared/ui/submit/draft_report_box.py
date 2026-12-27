"""Above the grid: why the draft was not sent. The rows' failures are the grid's, not listed here."""

from nicegui import ui

from _shared.core.warehouse.draft_check.failure_status import FailureStatus
from _shared.core.warehouse.draft_check.failures_feedback_draft import FailuresFeedbackDraft

_STATUS_ICONS = {
    FailureStatus.FAIL: ("error", "negative"),
    FailureStatus.WARN: ("warning", "warning"),
}


class DraftReportBox(ui.card):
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
        self._show("cancel", headline, failures)

    def show_problem(self, text: str) -> None:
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
