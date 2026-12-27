"""A started load is never read again: a draft that passed its check is assumed published.

A load started as the server stops, before its day is saved, is not seen: the draft goes on as never sent.
"""

import asyncio
import logging
from datetime import date

from _shared.core import databricks_api
from _shared.core.draft import Draft
from _shared.core.lakebase.lakebase_connection import DatabaseError

logger = logging.getLogger(__name__)

JOB_NAME = "load_dataset"
SOURCE = "lakebase"


async def start_load(draft: Draft, allow_overwrite: bool, today: date) -> int:
    """allow_overwrite: False when the check found no row to replace, so a row silver has refuses the load.

    Its day not saved: the load goes on, a warning logged, and the draft goes on as never sent.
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
