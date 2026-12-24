"""A draft's submissions: its rows sent to the warehouse, a run of load_dataset that reads the draft's table itself,
and the draft made new once a submitted draft's day is over. What every web app's Submit shares, nothing of how it is
shown.

- the user's part ends when the load has started: its check passed (draft_check.py), the load is the engineer's. the
  web apps never read a run
- the draft's state is read from its rows (draft.py) and the day of its last Submit whose load started
  - new: no rows, or rows whose last Submit was before today, in the data's timezone. made as the page opens
    (open_draft)
  - open: rows never sent, whatever their day, or sent today: a Submit again is a correction
- the rows stay after Submit, and can be edited while the load runs (owner, 2026-12-23): an edit before ingest copies
  the table goes into bronze unchecked by Submit, and the load's own tests judge it
- a load started as the server stops, before its day is saved, is not seen: the draft goes on as never sent
"""

import logging
from datetime import date

from _shared.core.database.lakebase import DatabaseError
from _shared.core.draft import Draft
from _shared.core.warehouse import load_dataset

logger = logging.getLogger(__name__)


def open_draft(draft: Draft, today: date) -> None:
    """Makes the draft new when it has no rows, or when its last Submit was before today, in the data's timezone. Rows
    never sent stay, whatever their day, and the draft goes on.

    - DatabaseError: the database not reached. DatabricksApiError: the rooms not read, for a new draft
    """
    if not draft.has_rows():
        draft.start()
        return
    submitted_on = draft.read_last_submitted_on()
    if submitted_on is not None and submitted_on < today:
        draft.start()


async def start_load(draft: Draft, allow_overwrite: bool, today: date) -> int:
    """Starts the load of the draft, made ready for Submit and checked before (Draft.prepare_for_submit,
    draft_check.py), and saves today as the day of its last Submit. Returns the run's id: nothing waits for its end.

    - allow_overwrite: the answer to Submit's question, its rows replacing silver's of the same business key. false
      when the check found none
    - today: the day of the Submit, in the data's timezone
    - DatabricksApiError: not started. the rows as they were made ready
    - the day not saved, the database not reached: the load goes on, a warning logged, and the draft goes on as never
      sent
    """
    run_id = await load_dataset.start_run(draft.DATASET, draft.name, allow_overwrite)
    try:
        draft.write_last_submitted_on(today)
    except DatabaseError as error:
        logger.warning("%s: run %s started, its day not saved: %r", draft.name, run_id, error)
    return run_id
