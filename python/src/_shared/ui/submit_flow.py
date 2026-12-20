"""What Submit starts, the same for every web app: the question, the draft made ready, written to the landing
volume and its load started, then the load shown in the page, which reads it from Databricks itself. A page that opens
reads the latest load of its draft's file of today the same way: a refresh, a second tab and a restart of the web app
are one case.

What it asks of the draft and the submission is core (_shared/core/warehouse/submission.py, load_dataset.py): here how
it is shown.
"""

import logging
from collections.abc import Callable

from nicegui import ui

from _shared.core import clock
from _shared.core.database.lakebase import DatabaseError
from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.core.warehouse.load_outcome import LoadOutcome, read_run_outcome
from _shared.core.warehouse.load_step import FIRST_LOAD_STEPS, read_load_steps
from _shared.core.warehouse.submission import Submission, find_todays_run
from _shared.core.work_in_progress_csv import WorkInProgressCsv
from _shared.ui.load_dialog import LoadDialog
from _shared.ui.load_report_box import LoadReportBox

# seconds between two looks at a run
POLL_INTERVAL = 1.0
# one set of texts for every dataset: they name no part of one, such as a walk
_REPLACE_QUESTION = "Today's submission is there already. Replace its readings with these?"

logger = logging.getLogger(__name__)


def do_nothing(*_: object) -> None:
    """A callback the page does not give."""


class SubmitFlow:
    """The draft's Submit and its load, in the page that makes it: its question, its load dialog, and its report box,
    drawn where the flow is made, above the page's grid.

    - Submit: the page's own button, wherever it likes, calls submit. whether it is allowed is the page's
    - one dialog from the click: the load dialog, its spinner while Databricks is asked, its question when today's file
      is there, then the load's steps. Submit stopped, by Cancel or an error: the dialog closed
    - as the page opens: the latest run of the draft's file of today read once. Not ended, followed; ended, its
      outcome shown, but for a published one, which shows nothing
    - a run followed: Databricks asked every POLL_INTERVAL, its steps in the load dialog, until it ends, however long.
      A run stuck, or Databricks not reached: the user reloads the page. Nothing asked while no run is followed: a
      load started in another tab is seen on a reload, or at Submit, which follows it
    - published: the load dialog stays open with the rows replaced, the report box hidden. Done closes it, then calls
      the page's on_user_done, such as back to the home page
    - not published: the dialog closed, the load's state and its failures of the file in the report box; no report,
      the box says why
    - knows no grid: on_load_ended gives the page the outcome, to highlight its rows
    - the page's callbacks, each optional:
      - on_user_done: Done of a published load clicked
      - on_load_ended: given the outcome of a run that ended, followed or read as the page opened
    """

    def __init__(
        self,
        draft: WorkInProgressCsv,
        on_user_done: Callable[[], None] = do_nothing,
        on_load_ended: Callable[[LoadOutcome], None] = do_nothing,
    ) -> None:
        self._draft = draft
        self._on_user_done = on_user_done
        self._on_load_ended = on_load_ended
        # the run followed: None while none is
        self._run_id: int | None = None
        # a Submit not finished, so a second click starts nothing
        self._is_submitting = False
        # one dialog for the page, from the click on Submit to the load's end: its question included
        self._load_dialog = LoadDialog(on_done=self._finish)
        # why the load was not published: hidden until one is not
        self._report_box = LoadReportBox()
        # each look at the followed run, once the one before has ended: on only while a run is followed
        # - a timer: it stops with the page's client
        self._poll_timer = ui.timer(POLL_INTERVAL, self._look_at_run, active=False)
        # the latest run, read once the page is connected: a timer once, in the page's context
        ui.timer(0, self._read_latest_run, once=True)

    async def submit(self) -> None:
        """Submits the draft, in one order for every dataset:

        1. the moment taken, the submission made from it: its file named
        2. Databricks asked for the file's latest run: one not ended, followed, nothing done. Not reached, not submitted
        3. the file of the day looked up in the landing volume: the question first. Cancel, nothing written.
        4. the draft made ready with the moment
        5. the draft written to the landing volume and its load started, then followed. Not started: why, in the
           report box, the draft as it was made ready

        - the draft not read or written at 4, or at 5 before its load is started: not submitted, why
        - the load dialog open from the click, its spinner until the question or the load's steps. Closed when
          Submit stops before a load is followed
        """
        if self._is_submitting:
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
        submission = Submission(self._draft, moment)
        self._load_dialog.show_checking(submission.file_name)
        try:
            run = await find_todays_run(self._draft, moment.date())
        except DatabricksApiError as error:
            ui.notify(f"Not submitted, Databricks not reached: {error}", type="negative")
            return
        if run is not None and not run.has_ended():
            self._follow(run.run_id, submission.file_name)
            return
        try:
            is_overwriting = await submission.is_overwriting()
        except DatabricksApiError as error:
            ui.notify(f"Not submitted, today's submission not looked up: {error}", type="negative")
            return
        if is_overwriting and not await self._load_dialog.ask(_REPLACE_QUESTION, "Replace", "save"):
            return
        try:
            self._draft.prepare_for_submit(moment)
        except (DatabaseError, DatabricksApiError, ValueError) as error:
            ui.notify(f"Not submitted: {error}", type="negative")
            return
        try:
            run_id = await submission.start_load()
        except (DatabaseError, DatabricksApiError) as error:
            logger.warning("%s: not loaded: %r", submission.file_name, error)
            self._show_outcome(LoadOutcome.unreported(f"Not loaded: {error}"))
            return
        self._follow(run_id, submission.file_name)

    async def _read_latest_run(self) -> None:
        """As the page opens: the latest run of the draft's file of today. Not ended, followed; ended, its outcome,
        but for a published one, which shows nothing. Databricks not reached: the page as it is, a warning logged."""
        today = clock.today()
        try:
            run = await find_todays_run(self._draft, today)
        except DatabricksApiError as error:
            logger.warning("%s: its latest load not read: %r", self._draft.name, error)
            return
        if run is None:
            return
        if not run.has_ended():
            self._follow(run.run_id, self._draft.get_landing_file_name(today))
            return
        outcome = await read_run_outcome(run)
        self._on_load_ended(outcome)
        if not outcome.is_published:
            self._show_outcome(outcome)

    def _follow(self, run_id: int, file_name: str) -> None:
        """The run followed: the load dialog open, waiting for its turn until the run is first looked at, then looked
        at every POLL_INTERVAL."""
        self._run_id = run_id
        self._load_dialog.show(file_name, FIRST_LOAD_STEPS)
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
            outcome = await read_run_outcome(run)
            self._on_load_ended(outcome)
            self._show_outcome(outcome)

    def _show_outcome(self, outcome: LoadOutcome) -> None:
        """Published: the dialog stays open with the rows replaced and Done, the report of an earlier load hidden.
        Not published: the dialog closed, why in the report box: the load's state and its failures of the file, or
        why there is no report."""
        if outcome.is_published:
            self._load_dialog.show_published(outcome.replaced_rows)
            self._report_box.set_visibility(False)
            return
        self._load_dialog.close()
        if outcome.is_reported:
            self._report_box.show_failures(outcome.headline, outcome.failures_load)
        else:
            self._report_box.show_problem(outcome.headline)

    def _finish(self) -> None:
        """Done, after a published load: the dialog closed, then the page's on_user_done."""
        self._load_dialog.close()
        self._on_user_done()
