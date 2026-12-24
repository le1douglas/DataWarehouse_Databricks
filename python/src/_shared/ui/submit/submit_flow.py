"""What Submit starts, the same for every web app: the draft made ready, checked by the warehouse's own rules, the
question when it would replace rows, then its load started. The user's part ends there: the load is the engineer's,
and the page never reads it.

What it asks of the draft, its check and the submission is core (_shared/core/warehouse/draft_check/draft_check.py,
submission.py): here how it is shown.
"""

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


def do_nothing(*_: object) -> None:
    """A callback the page does not give."""


class SubmitFlow:
    """The draft's Submit, in the page that makes it: its check, its question, its submit dialog, and its report box,
    drawn where the flow is made, above the page's grid.

    - Submit: the page's own button, wherever it likes, calls submit. whether it is allowed is the page's
    - one dialog from the click: the submit dialog, its spinner while the draft is checked, its question, then
      Submitted and Done once the load has started. Submit stopped, by Cancel, a failed check or an error: the dialog
      closed
    - the check's failures: those of the rows given to the page (on_failures), to highlight its grid, those of the
      draft as a whole in the report box. nothing sent
    - Done closes the dialog, then calls the page's on_user_done, such as back to the home page
    - knows no grid: on_failures gives the page the failures of the rows
    - the page's callbacks, each optional:
      - on_user_done: Done clicked, the load started
      - on_failures: given the failures of the rows of each check, none when it passed
    """

    def __init__(
        self,
        draft: Draft,
        on_user_done: Callable[[], None] = do_nothing,
        on_failures: Callable[[list[FailuresFeedbackRow]], None] = do_nothing,
    ) -> None:
        self._draft = draft
        self._on_user_done = on_user_done
        self._on_failures = on_failures
        # a Submit not finished, so a second click starts nothing
        self._is_submitting = False
        # one dialog for the page, from the click on Submit to Done: its question included
        self._submit_dialog = SubmitDialog(on_done=self._finish)
        # why the draft was not sent: hidden until then
        self._report_box = DraftReportBox()

    async def submit(self) -> None:
        """Submits the draft, in one order for every dataset:

        1. now taken: the Submit's moment
        2. the draft made ready with it
        3. the draft checked by the warehouse (draft_check.py). Not checked: nothing sent, the user told to try again.
           Failures: shown, nothing sent
        4. rows the load would replace in silver: the question, overwrite or not, with how many and which days. Cancel
           or no: nothing sent. None: no question
        5. its load started with the answer: Submitted. Not started: why, in the report box, the draft as it was made
           ready

        - the draft not read or written at 2: not submitted, why
        - the submit dialog open from the click, its spinner until the question or Submitted. Closed when Submit stops
          before its load has started
        """
        if self._is_submitting:
            return
        self._is_submitting = True
        try:
            if not await self._submit():
                self._submit_dialog.close()
        finally:
            self._is_submitting = False

    async def _submit(self) -> bool:
        """True once the load has started, False when Submit stopped before."""
        now = clock.now()
        # what is submitted, in words: the draft's name, such as morning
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
        """Whether the load may start: no row to replace, or Overwrite answered. Don't overwrite and Cancel both send
        nothing."""
        if not check.overwritten:
            return True
        days = ", ".join(check.get_overwritten_days()) or "these days"
        question = f"{len(check.overwritten)} readings of {days} were submitted already. Overwrite them?"
        return await self._submit_dialog.ask(question, _OVERWRITE_NOTE, "Don't overwrite", "Overwrite")

    def _finish(self) -> None:
        """Done, the load started: the dialog closed, then the page's on_user_done."""
        self._submit_dialog.close()
        self._on_user_done()
