"""A draft's submission: its load started, a run of the Databricks job load_dataset that reads the draft's table
itself, and the day of its Submit saved, by which the draft starts new once that day is over (Draft.open). What every
web app's Submit shares, nothing of how it is shown.

- the user's part ends when the load has started: its check passed (draft_check.py), the load is the engineer's.
  started only, never read again: a draft that passed its check is assumed published, and a load that is not is the
  engineer's to look into, in the job's runs
- the run: the dataset and the draft, whose table in the web apps' database the load reads itself
  (databricks/src/load_dataset/ingest/ingest_lakebase.py), and whether it may replace silver's rows
  (databricks/resources/load_dataset.job.yml)
- the draft's state is read from its rows (draft.py) and the day of its last Submit whose load started
  - new: no rows, or rows whose last Submit was before today, in the data's timezone. made as the page opens
    (Draft.open)
  - open: rows never sent, whatever their day, or sent today: a Submit again is a correction
- the rows stay after Submit, and can be edited while the load runs (owner, 2026-12-23): an edit before ingest copies
  the table goes into bronze unchecked by Submit, and the load's own tests judge it
- a load started as the server stops, before its day is saved, is not seen: the draft goes on as never sent
"""

import asyncio
import logging
from datetime import date

from _shared.core import databricks_api
from _shared.core.draft import Draft
from _shared.core.lakebase.lakebase_connection import DatabaseError

logger = logging.getLogger(__name__)

JOB_NAME = "load_dataset"
# the job's source of a draft: its table in the web apps' database
SOURCE = "lakebase"


async def start_load(draft: Draft, allow_overwrite: bool, today: date) -> int:
    """Starts the load of the draft, made ready for Submit and checked before (Draft.prepare_for_submit,
    draft_check.py), and saves today as the day of its last Submit. Returns the run's id: nothing waits for its end.

    - allow_overwrite: the answer to Submit's question, its rows replacing silver's of the same business key. false
      when the check found none: a row silver has then refuses the load
    - today: the day of the Submit, in the data's timezone
    - the run started in a thread, as the client blocks. DatabricksApiError: not started, not reached or refused. the
      rows as they were made ready
    - the day not saved, the database not reached: the load goes on, a warning logged, and the draft goes on as never
      sent
    """
    parameters = {
        "dataset": draft.DATASET,
        "source": SOURCE,
        "source_name": draft.name,
        "allow_overwrite": str(allow_overwrite).lower(),
    }
    run_id = await asyncio.to_thread(databricks_api.start_job, JOB_NAME, parameters)
    try:
        draft.write_last_submitted_on(today)
    except DatabaseError as error:
        logger.warning("%s: run %s started, its day not saved: %r", draft.name, run_id, error)
    return run_id
