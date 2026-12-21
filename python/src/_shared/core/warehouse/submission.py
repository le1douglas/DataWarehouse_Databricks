"""A draft's submissions: its walk sent to the warehouse, a run of load_dataset that reads the walk's table itself, and
the draft made new once a submitted walk's day is over. What every web app's Submit shares, nothing of how it is
shown.

- the draft's state is not kept anywhere: it is read from its rows (draft.py) and its walk's runs in Databricks,
  found by their parameters since the draft's day (find_latest_run)
  - new: no rows, or rows of an earlier day that were sent. made as the page opens (open_draft)
  - open: rows, and no run that has not ended
  - queued, loading: a run that has not ended. the page follows it, and the draft is not edited meanwhile
  - refused at ingest, refused, failed: its outcome shown, the walk fixed and sent again
  - published: the walk shows what was sent. a Submit the same day is a correction
- the rows stay after Submit: what bronze got, the walk locked while its load runs
"""

import logging
from datetime import date, datetime, time

from _shared.core.draft import Draft
from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.settings import TIMEZONE

logger = logging.getLogger(__name__)


async def open_draft(draft: Draft, today: date) -> None:
    """Makes the draft new, today's, when it has no rows, or rows of an earlier day whose walk was sent since: a run
    of it that ended. Rows of an earlier day never sent stay, and the walk goes on.

    - DatabaseError: the database not reached. DatabricksApiError: the rooms not read, for a new draft
    - Databricks not reached for the runs: the rows kept, a warning logged. a walk is never lost for want of an answer
    """
    day = draft.read_day()
    if day is None:
        draft.start()
        return
    if day >= today:
        return
    try:
        run = await find_latest_run(draft)
    except DatabricksApiError as error:
        logger.warning("%s: its runs not read, its rows of %s kept: %r", draft.name, day, error)
        return
    if run is not None and run.has_ended():
        draft.start()


async def find_latest_run(draft: Draft) -> JobRun | None:
    """The latest run of the draft's walk since the start of its day, ended or not. None when it has none.

    - DatabaseError: the draft's day not read. DatabricksApiError: Databricks could not be reached or refused the call
    """
    midnight = datetime.combine(draft.get_day(), time.min, TIMEZONE)
    return await load_dataset.find_latest_run(draft.DATASET, draft.name, midnight)


async def is_loading(draft: Draft) -> bool:
    """Whether a run of the draft's walk has not ended yet, queued included. Databricks not reached: not known, so
    not loading, a warning logged."""
    try:
        run = await find_latest_run(draft)
    except DatabricksApiError as error:
        logger.warning("%s: its latest load not read: %r", draft.name, error)
        return False
    return run is not None and not run.has_ended()


async def start_load(draft: Draft, allow_overwrite: bool) -> int:
    """Starts the load of the draft's walk, made ready for Submit before (Draft.prepare_for_submit). Returns the run's
    id: nothing waits for its end here.

    - allow_overwrite: the answer to Submit's question, its rows replacing silver's of the same day and position
    - DatabricksApiError: not started. the rows as they were made ready
    """
    return await load_dataset.start_run(draft.DATASET, draft.name, allow_overwrite)
