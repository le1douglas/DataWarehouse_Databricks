"""One submission of a draft: written to its dataset's landing volume, as its submitted file of the day (the draft's
get_landing_file_name), then its load started, a run of load_dataset. What every web app's Submit shares, nothing of
how it is shown.

- the draft is deleted once its load has started, so a page closed meanwhile leaves no draft behind
- the run only in Databricks, nothing kept on the server: a page finds the latest run of its draft's file of the day
  (find_todays_run), and follows it itself (_shared/ui/submit_flow.py)
- anything but published: the file stays in the landing volume, and comes back as the draft, to be fixed and
  submitted again
"""

import logging
from datetime import date, datetime, time

from _shared.core.database.lakebase import DatabaseError
from _shared.core.warehouse import landing_files, load_dataset
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.core.work_in_progress_csv import WorkInProgressCsv
from _shared.settings import TIMEZONE

logger = logging.getLogger(__name__)


class Submission:
    """One submission of a draft, made at moment.

    - file_name: the draft's submitted file of the moment's day in the landing volume (get_landing_file_name)
    """

    def __init__(self, draft: WorkInProgressCsv, moment: datetime) -> None:
        self.dataset = draft.DATASET
        self.file_name = draft.get_landing_file_name(moment.date())
        self._draft = draft

    async def is_overwriting(self) -> bool:
        """Whether the file is already in the landing volume, which start_load overwrites: asked of the volume itself.

        - DatabricksApiError: not known
        """
        return await landing_files.is_there(self.dataset, self.file_name)

    async def start_load(self) -> int:
        """Writes the draft to the landing volume, starts its load, then deletes the draft. Returns the run's id:
        nothing waits for its end here.

        - DatabricksApiError or DatabaseError: not started, the draft kept. its file may be in the landing volume
          already: the next Submit asks before it replaces it
        """
        await landing_files.write(self.dataset, self.file_name, self._draft.read_bytes())
        run_id = await load_dataset.start_run(self.dataset, self.file_name)
        try:
            self._draft.delete()
        except DatabaseError as error:
            # the load has started all the same: the draft left is what was submitted
            logger.warning("%s: submitted, its draft not deleted: %r", self.file_name, error)
        return run_id


async def find_todays_run(draft: WorkInProgressCsv, today: date) -> JobRun | None:
    """The latest run of the draft's submitted file of today, ended or not. None when it has none.

    - DatabricksApiError: Databricks could not be reached or refused the call
    """
    midnight = datetime.combine(today, time.min, TIMEZONE)
    return await load_dataset.find_latest_run(draft.DATASET, draft.get_landing_file_name(today), midnight)


async def is_loading(draft: WorkInProgressCsv, today: date) -> bool:
    """Whether a run of the draft's submitted file of today has not ended yet, queued included. Databricks not
    reached: not known, so not loading, a warning logged."""
    try:
        run = await find_todays_run(draft, today)
    except DatabricksApiError as error:
        logger.warning("%s: its latest load not read: %r", draft.name, error)
        return False
    return run is not None and not run.has_ended()
