"""A draft's submissions: its walk sent to the warehouse, a run of load_dataset that reads the walk's table itself, and
the draft made new once a submitted walk's day is over. What every web app's Submit shares, nothing of how it is
shown.

- the draft's state is read from its rows (draft.py) and its last run in Databricks, by the id Submit saved
  (read_last_run)
  - new: no rows, or rows whose run has ended and started before today. made as the page opens (open_draft)
  - open: rows, and no run that has not ended
  - queued, loading: a run that has not ended. the page follows it, and the draft is not edited meanwhile
  - not published: rare, as Submit sent it only once its check passed (draft_check.py). the page says it did not go
    through, the engineer looks into it, and the draft can be sent again
  - published: the walk shows what was sent. a Submit the same day is a correction
- the rows stay after Submit: what bronze got, the walk locked while its load runs
- a run started as the server stops, before its id is saved, is not seen: a second Submit waits behind it in
  Databricks, and is refused as loaded before when nothing changed
"""

import logging
from datetime import date

from _shared.core.database.lakebase import DatabaseError
from _shared.core.draft import Draft
from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.settings import TIMEZONE

logger = logging.getLogger(__name__)


async def open_draft(draft: Draft, today: date) -> None:
    """Makes the draft new when it has no rows, or when its last run has ended and started before today, in the
    data's timezone. Rows never sent stay, whatever their day, and the walk goes on.

    - DatabaseError: the database not reached. DatabricksApiError: the rooms not read, for a new draft
    - Databricks not reached for the run: the rows kept, a warning logged. a walk is never lost for want of an answer
    """
    if not draft.has_rows():
        draft.start()
        return
    try:
        run = await read_last_run(draft)
    except DatabricksApiError as error:
        logger.warning("%s: its last run not read, its rows kept: %r", draft.name, error)
        return
    if run is not None and run.has_ended() and run.start_time.astimezone(TIMEZONE).date() < today:
        draft.start()


async def read_last_run(draft: Draft) -> JobRun | None:
    """The run the draft's latest Submit started, ended or not. None when it was not sent since it started.

    - DatabaseError: its id not read. DatabricksApiError: Databricks could not be reached or refused the call
    """
    run_id = draft.read_last_run_id()
    return None if run_id is None else await load_dataset.get_run(run_id)


async def is_loading(draft: Draft) -> bool:
    """Whether the draft's last run has not ended yet, queued included. Databricks or the database not reached: not
    known, so not loading, a warning logged."""
    try:
        run = await read_last_run(draft)
    except (DatabaseError, DatabricksApiError) as error:
        logger.warning("%s: its last load not read: %r", draft.name, error)
        return False
    return run is not None and not run.has_ended()


async def start_load(draft: Draft, allow_overwrite: bool) -> int:
    """Starts the load of the draft, made ready for Submit and checked before (Draft.prepare_for_submit,
    draft_check.py), and saves its run's id. Returns the id: nothing waits for its end here.

    - allow_overwrite: the answer to Submit's question, its rows replacing silver's of the same business key. false
      when the check found none
    - DatabricksApiError: not started. the rows as they were made ready
    - the id not saved, the database not reached: the run goes on, followed by this page, a warning logged. a page that
      opens later does not see it
    """
    run_id = await load_dataset.start_run(draft.DATASET, draft.name, allow_overwrite)
    try:
        draft.write_last_run_id(run_id)
    except DatabaseError as error:
        logger.warning("%s: run %s started, its id not saved: %r", draft.name, run_id, error)
    return run_id
