"""The load report box of a page that submits a draft: above its grid, why it was not sent, its check's failures of the
draft as a whole, or why its load was not published."""

from nicegui import ui

from _shared.core.warehouse.failures_feedback_load import FailuresFeedbackLoad

# each status of a failure of the draft as a whole: its icon and its color
_STATUS_ICONS = {
    "error": ("report", "negative"),
    "fail": ("error", "negative"),
    "warn": ("warning", "warning"),
    "skipped": ("skip_next", "grey"),
}


class LoadReportBox(ui.card):
    """A headline, and below it each failure of the draft as a whole.

    - hidden until a check fails or cannot run, or a load is not published: each one shows its own
    - a published load is the load dialog's: it ends there
    - the failures of the rows are the grid's: highlighted there, not listed here
    """

    def __init__(self) -> None:
        super().__init__()
        self.classes("w-full")
        self._failures: list[FailuresFeedbackLoad] = []
        with self:
            with ui.row().classes("items-center"):
                self._icon = ui.icon("", size="md", color="negative")
                self._headline = ui.label().classes("text-lg")
            self._draw_failures()
        self.set_visibility(False)

    def show_failures(self, headline: str, failures: list[FailuresFeedbackLoad]) -> None:
        """A check that failed: the headline, and its failures of the draft as a whole."""
        self._show("cancel", headline, failures)

    def show_problem(self, text: str) -> None:
        """No failures to show: the check could not run, the load not started, or not published."""
        self._show("cloud_off", text, [])

    def _show(self, icon: str, headline: str, failures: list[FailuresFeedbackLoad]) -> None:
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
