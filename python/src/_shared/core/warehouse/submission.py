"""One submission of a draft: its load started, a run of load_dataset, whose first task moves the draft to its
dataset's landing volume, as its submitted file of the day (the draft's get_landing_file_name). What every web app's
Submit shares, nothing of how it is shown.

- the web app writes no file: Airflow copies the draft to the landing volume, then deletes it, so no edit after that
  reaches the load, and a page closed meanwhile leaves no draft behind
- the run only in Airflow, nothing kept on the server: a page finds the latest run of its draft's file of the day
  (find_todays_run), and follows it itself (_shared/ui/submit_flow.py)
- anything but published: the file stays in the landing volume, and comes back as the draft, to be fixed and
  submitted again
"""

import logging
from datetime import date, datetime

import httpx

from _shared.core.warehouse import landing_files, load_dataset
from _shared.core.warehouse.airflow_api import DagRun
from _shared.core.work_in_progress_csv import WorkInProgressCsv

logger = logging.getLogger(__name__)


class Submission:
    """One submission of a draft, made at moment: its load, which moves the draft to the landing volume first.

    - file_name: the draft's submitted file of the moment's day in the landing volume (get_landing_file_name)
    """

    def __init__(self, draft: WorkInProgressCsv, moment: datetime) -> None:
        self.dataset = draft.DATASET
        self.file_name = draft.get_landing_file_name(moment.date())
        self._draft = draft

    async def is_overwriting(self) -> bool:
        """Whether the file is already in the landing volume, which the load overwrites: asked of the volume itself,
        through Airflow (find_landing_file), a run waited for.

        - RuntimeError, TimeoutError, httpx.HTTPError: not known
        """
        return await landing_files.is_there(self.dataset, self.file_name)

    async def start_load(self) -> str:
        """Starts the load of the draft and returns its run's id. Nothing waits for it here.

        - httpx.HTTPError: not started, as Airflow could not be reached or refused it
        """
        return await load_dataset.start_run(self.dataset, self._draft.name, self.file_name)


async def find_todays_run(draft: WorkInProgressCsv, today: date) -> DagRun | None:
    """The latest run of the draft's submitted file of today, ended or not. None when it has none.

    - httpx.HTTPError: Airflow could not be reached or refused the call
    """
    return await load_dataset.find_latest_run(draft.get_landing_file_name(today))


async def is_loading(draft: WorkInProgressCsv, today: date) -> bool:
    """Whether a run of the draft's submitted file of today has not ended yet, queued included. Airflow not reached:
    not known, so not loading, a warning logged."""
    try:
        run = await find_todays_run(draft, today)
    except httpx.HTTPError as error:
        logger.warning("%s: its latest load not read: %r", draft.name, error)
        return False
    return run is not None and not run.has_ended()
