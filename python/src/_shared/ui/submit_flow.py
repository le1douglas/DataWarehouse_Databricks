"""What Submit starts, the same for every web app: the draft made ready, checked by the warehouse's own rules, the
question when it would replace rows, then its load started and shown in the page, which reads it from Databricks
itself. A page that opens reads the last load of its draft's walk the same way: a refresh, a second tab or phone and a
restart of the web app are one case.

What it asks of the draft, its check and the submission is core (_shared/core/warehouse/draft_check.py,
submission.py, load_dataset.py): here how it is shown.
"""

import logging
from collections.abc import Callable

from nicegui import ui

from _shared.core import clock
from _shared.core.database.lakebase import DatabaseError
from _shared.core.draft import Draft
from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.core.warehouse.draft_check import DraftCheck, DraftCheckError, check_draft
from _shared.core.warehouse.failures_feedback_row import FailuresFeedbackRow
from _shared.core.warehouse.load_step import FIRST_LOAD_STEPS, read_load_steps
from _shared.core.warehouse.submission import read_last_run, start_load
from _shared.ui.load_dialog import LoadDialog
from _shared.ui.load_report_box import LoadReportBox

# seconds between two looks at a run
POLL_INTERVAL = 1.0
# one set of texts for every dataset: they name no part of one, such as a walk
_OVERWRITE_NOTE = "Overwritten readings cannot be brought back. Don't overwrite: nothing is submitted"
_NOT_PASSED = "Not submitted: correct the highlighted readings, then submit again"
_NOT_CHECKED = "Not submitted, the readings could not be checked: try again later"
_NOT_PUBLISHED = "The submission did not go through: it is looked into. The readings are kept"

logger = logging.getLogger(__name__)


def do_nothing(*_: object) -> None:
    """A callback the page does not give."""


class SubmitFlow:
    """The draft's Submit and its load, in the page that makes it: its check, its question, its load dialog, and its
    report box, drawn where the flow is made, above the page's grid.

    - Submit: the page's own button, wherever it likes, calls submit. whether it is allowed is the page's
    - one dialog from the click: the load dialog, its spinner while Databricks is asked and the draft checked, its
      question, then the load's steps. Submit stopped, by Cancel, a failed check or an error: the dialog closed
    - the check's failures: those of the rows given to the page (on_failures), to highlight its grid, those of the
      draft as a whole in the report box. nothing sent
    - as the page opens: the draft's last run read once. Not ended, followed; ended and not published, the report box
      says so. Submit does nothing until it is read: the page keeps its button disabled until on_latest_run_read
    - a run followed: Databricks asked every POLL_INTERVAL, its steps in the load dialog, until it ends, however long.
      A run stuck, or Databricks not reached: the user reloads the page. Nothing asked while no run is followed: a
      load started in another tab is seen on a reload, or at Submit, which follows it
    - published: the load dialog stays open, the report box hidden. Done closes it, then calls the page's
      on_user_done, such as back to the home page
    - not published: rare, as the draft passed its check. the dialog closed, the report box says it did not go
      through: the engineer reads why in the run
    - knows no grid: on_failures gives the page the failures of the rows
    - the page's callbacks, each optional:
      - on_user_done: Done of a published load clicked
      - on_failures: given the failures of the rows of each check, none when it passed
      - on_latest_run_read: the latest run read as the page opened, whatever it found, so Submit may start
    """

    def __init__(
        self,
        draft: Draft,
        on_user_done: Callable[[], None] = do_nothing,
        on_failures: Callable[[list[FailuresFeedbackRow]], None] = do_nothing,
        on_latest_run_read: Callable[[], None] = do_nothing,
    ) -> None:
        self._draft = draft
        self._on_user_done = on_user_done
        self._on_failures = on_failures
        self._on_latest_run_read = on_latest_run_read
        # the latest run read as the page opens, whatever it found: before it, a Submit would have its dialog closed
        # and its load hidden by the outcome of the run before
        self._has_read_latest_run = False
        # the run followed: None while none is
        self._run_id: int | None = None
        # a Submit not finished, so a second click starts nothing
        self._is_submitting = False
        # one dialog for the page, from the click on Submit to the load's end: its question included
        self._load_dialog = LoadDialog(on_done=self._finish)
        # why the draft was not sent, or its load not published: hidden until then
        self._report_box = LoadReportBox()
        # each look at the followed run, once the one before has ended: on only while a run is followed
        # - a timer: it stops with the page's client
        self._poll_timer = ui.timer(POLL_INTERVAL, self._look_at_run, active=False)
        # the latest run, read once the page is connected: a timer once, in the page's context
        ui.timer(0, self._read_latest_run, once=True)

    async def submit(self) -> None:
        """Submits the draft, in one order for every dataset:

        1. the moment taken
        2. Databricks asked for the walk's last run: one not ended, followed, nothing done. Not reached, not submitted
        3. the draft made ready with the moment
        4. the draft checked by the warehouse (draft_check.py). Not checked: nothing sent, the user told to try again.
           Failures: shown, nothing sent
        5. rows the load would replace in silver: the question, overwrite or not, with how many and which days. Cancel
           or no: nothing sent. None: no question
        6. its load started with the answer, then followed. Not started: why, in the report box, the draft as it was
           made ready

        - the draft not read or written at 2 or 3: not submitted, why
        - the load dialog open from the click, its spinner until the question or the load's steps. Closed when
          Submit stops before a load is followed
        """
        if self._is_submitting or not self._has_read_latest_run:
            return
        self._is_submitting = True
        try:
            await self._submit()
        finally:
            self._is_submitting = False
            if self._run_id is None:
                self._load_dialog.close()

    async def _submit(self) -> None:
        moment = clock.now()
        try:
            submitted = self._describe_draft()
            self._load_dialog.show_checking(submitted, "Checking the latest submission")
            run = await read_last_run(self._draft)
        except DatabaseError as error:
            ui.notify(f"Not submitted, the draft not read: {error}", type="negative")
            return
        except DatabricksApiError as error:
            ui.notify(f"Not submitted, Databricks not reached: {error}", type="negative")
            return
        if run is not None and not run.has_ended():
            self._follow(run.run_id, submitted)
            return
        try:
            self._draft.prepare_for_submit(moment)
        except (DatabaseError, DatabricksApiError, ValueError) as error:
            ui.notify(f"Not submitted: {error}", type="negative")
            return
        self._load_dialog.show_checking(submitted, "Checking the readings")
        try:
            check = await check_draft(self._draft)
        except DraftCheckError as error:
            logger.warning("%s: not checked: %r", submitted, error)
            self._report_box.show_problem(_NOT_CHECKED)
            return
        self._on_failures(check.failures_rows)
        if not check.passes():
            self._report_box.show_failures(_NOT_PASSED, check.failures_draft)
            return
        self._report_box.set_visibility(False)
        allow_overwrite = await self._ask_overwrite(check)
        if allow_overwrite is not True:
            return
        try:
            run_id = await start_load(self._draft, allow_overwrite=bool(check.overwritten))
        except DatabricksApiError as error:
            logger.warning("%s: not loaded: %r", submitted, error)
            self._report_box.show_problem(f"Not loaded: {error}")
            return
        self._follow(run_id, submitted)

    async def _ask_overwrite(self, check: DraftCheck) -> bool | None:
        """True when the load may start: no row to replace, or Overwrite answered. False for Don't overwrite, None for
        Cancel."""
        if not check.overwritten:
            return True
        days = ", ".join(check.get_overwritten_days()) or "these days"
        question = f"{len(check.overwritten)} readings of {days} were submitted already. Overwrite them?"
        return await self._load_dialog.ask(question, _OVERWRITE_NOTE, "Don't overwrite", "Overwrite")

    async def _read_latest_run(self) -> None:
        """As the page opens: the draft's last run. Not ended, followed; ended and not published, the report box says
        so. Databricks or the database not reached: the page as it is, a warning logged. Then, whatever it found,
        Submit may start (on_latest_run_read)."""
        try:
            await self._show_latest_run()
        finally:
            self._has_read_latest_run = True
            self._on_latest_run_read()

    async def _show_latest_run(self) -> None:
        """The latest run followed, or a run not published said."""
        try:
            run = await read_last_run(self._draft)
        except (DatabaseError, DatabricksApiError) as error:
            logger.warning("%s: its latest load not read: %r", self._draft.name, error)
            return
        if run is None:
            return
        if not run.has_ended():
            self._follow(run.run_id, self._describe_draft())
            return
        if not load_dataset.is_published(run):
            self._report_box.show_problem(_NOT_PUBLISHED)

    def _follow(self, run_id: int, submitted: str) -> None:
        """The run followed: the load dialog open, waiting for its turn until the run is first looked at, then looked
        at every POLL_INTERVAL."""
        self._run_id = run_id
        self._load_dialog.show(submitted, FIRST_LOAD_STEPS)
        self._poll_timer.activate()

    async def _look_at_run(self) -> None:
        """One look at the followed run: its steps in the dialog, then, once it has ended, its outcome. A look that
        fails is logged and looked at again at the next tick."""
        run_id = self._run_id
        if run_id is None:
            return
        try:
            run: JobRun = await load_dataset.get_run(run_id)
        except DatabricksApiError as error:
            logger.warning("run %s: its state not read, read again: %r", run_id, error)
            return
        self._load_dialog.show_steps(read_load_steps(run.state, run.task_states))
        if run.has_ended():
            self._poll_timer.deactivate()
            self._run_id = None
            self._show_end(run)

    def _show_end(self, run: JobRun) -> None:
        """Published: the dialog stays open with Done, the report of an earlier load hidden. Not published: the dialog
        closed, the report box says it did not go through."""
        if load_dataset.is_published(run):
            self._load_dialog.show_published()
            self._report_box.set_visibility(False)
            return
        logger.warning("run %s: ended, not published", run.run_id)
        self._load_dialog.close()
        self._report_box.show_problem(_NOT_PUBLISHED)

    def _describe_draft(self) -> str:
        """What is submitted, in words: the draft's name, such as morning."""
        return self._draft.name

    def _finish(self) -> None:
        """Done, after a published load: the dialog closed, then the page's on_user_done."""
        self._load_dialog.close()
        self._on_user_done()
