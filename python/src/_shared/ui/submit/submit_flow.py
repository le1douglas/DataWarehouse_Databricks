import logging
from collections.abc import Callable

from nicegui import ui

from _shared.core import clock
from _shared.core.databricks_api import DatabricksApiError
from _shared.core.draft import Draft
from _shared.core.lakebase.lakebase_connection import DatabaseError
from _shared.core.submission import start_load
from _shared.core.warehouse.draft_check.draft_check import DraftCheck, DraftCheckError, check_draft
from _shared.core.warehouse.draft_check.failures_feedback_row import FailuresFeedbackRow
from _shared.ui.submit.draft_report_box import DraftReportBox
from _shared.ui.submit.submit_dialog import SubmitDialog

# one set of texts for every dataset: they name no part of one, such as a draft
_OVERWRITE_NOTE = "Overwritten readings cannot be brought back. Don't overwrite: nothing is submitted"
_NOT_PASSED = "Not submitted: correct the highlighted readings, then submit again"
_NOT_CHECKED = "Not submitted, the readings could not be checked: try again later"

logger = logging.getLogger(__name__)


def do_nothing(*_: object) -> None: ...


class SubmitFlow:
    """Knows no grid: on_failures gives the page the failures of the rows."""

    def __init__(
        self,
        draft: Draft,
        on_user_done: Callable[[], None] = do_nothing,
        on_failures: Callable[[list[FailuresFeedbackRow]], None] = do_nothing,
    ) -> None:
        self._draft = draft
        self._on_user_done = on_user_done
        self._on_failures = on_failures
        # a second click starts nothing while one runs
        self._is_submitting = False
        self._submit_dialog = SubmitDialog(on_done=self._finish)
        self._report_box = DraftReportBox()

    async def submit(self) -> None:
        if self._is_submitting:
            return
        self._is_submitting = True
        try:
            if not await self._submit():
                self._submit_dialog.close()
        finally:
            self._is_submitting = False

    async def _submit(self) -> bool:
        now = clock.now()
        submitted = self._draft.name
        self._submit_dialog.show_checking(submitted, "Checking the readings")
        try:
            self._draft.prepare_for_submit(now)
        except (DatabaseError, ValueError) as error:
            ui.notify(f"Not submitted: {error}", type="negative")
            return False
        try:
            check = await check_draft(self._draft)
        except DraftCheckError as error:
            logger.warning("%s: not checked: %r", submitted, error)
            self._report_box.show_problem(_NOT_CHECKED)
            return False
        self._on_failures(check.failures_rows)
        if not check.passes():
            self._report_box.show_failures(_NOT_PASSED, check.failures_draft)
            return False
        self._report_box.set_visibility(False)
        if not await self._is_load_allowed(check):
            return False
        try:
            await start_load(self._draft, allow_overwrite=bool(check.overwritten), today=now.date())
        except DatabricksApiError as error:
            logger.warning("%s: not loaded: %r", submitted, error)
            self._report_box.show_problem(f"Not loaded: {error}")
            return False
        self._submit_dialog.show_submitted(submitted)
        return True

    async def _is_load_allowed(self, check: DraftCheck) -> bool:
        if not check.overwritten:
            return True
        days = ", ".join(check.get_overwritten_days()) or "these days"
        question = f"{len(check.overwritten)} readings of {days} were submitted already. Overwrite them?"
        return await self._submit_dialog.ask(question, _OVERWRITE_NOTE, "Don't overwrite", "Overwrite")

    def _finish(self) -> None:
        self._submit_dialog.close()
        self._on_user_done()
