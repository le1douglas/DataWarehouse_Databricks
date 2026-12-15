"""One submission of a draft: its file written to its dataset's folder of the user files (the draft's
get_submitted_file_path), then its load started, a run of load_dataset. What every web app's Submit shares, nothing of
how it is shown.

- only once the file is written, the submission is loaded: the file, never the working file, which is deleted
- the run only in Airflow, nothing kept on the server: a page finds the latest run of its draft's file of the day
  (find_todays_run), and follows it itself (_shared/ui/submit_flow.py)
- anything but published: the file stays, to be fixed and submitted again
"""

import logging
import shutil
from datetime import date, datetime

import httpx

from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.airflow_api import DagRun
from _shared.core.work_in_progress_csv import WorkInProgressCsv

logger = logging.getLogger(__name__)


class Submission:
    """One submission of a draft, made at moment: its file in its dataset's folder of the user files, and its load.

    - target: the draft's submitted file of the moment's day (get_submitted_file_path), written before start_load
      (write): the load reads it alone, so no edit of the draft reaches it
    """

    def __init__(self, draft: WorkInProgressCsv, moment: datetime) -> None:
        self.dataset = draft.DATASET
        self.target = draft.get_submitted_file_path(moment.date())
        self._draft = draft

    def write(self) -> None:
        """Copies the draft's working file to target as it is, overwriting a file there, then deletes the working
        file, before start_load: nothing added on the way. Makes the folder of target when missing.

        - the working file made again from target at its next read or write (WorkInProgressCsv._create)
        - OSError: the file could not be written, or the working file deleted
        """
        self.target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self._draft.path, self.target)
        self._draft.delete()

    @property
    def file_name(self) -> str:
        """The name of target, such as 2026-12-15-morning.csv: what the load dialog shows."""
        return self.target.name

    def is_overwriting(self) -> bool:
        """Whether the file is already there, which writing it overwrites."""
        return self.target.exists()

    async def start_load(self) -> str:
        """Starts the load of the file written and returns its run's id. Nothing waits for it here.

        - httpx.HTTPError: not started, as Airflow could not be reached or refused it
        """
        return await load_dataset.start_run(self.dataset, self.target)


async def find_todays_run(draft: WorkInProgressCsv, today: date) -> DagRun | None:
    """The latest run of the draft's submitted file of today, ended or not. None when it has none.

    - httpx.HTTPError: Airflow could not be reached or refused the call
    """
    return await load_dataset.find_latest_run(draft.get_submitted_file_path(today))


async def is_loading(draft: WorkInProgressCsv, today: date) -> bool:
    """Whether a run of the draft's submitted file of today has not ended yet, queued included. Airflow not reached:
    not known, so not loading, a warning logged."""
    try:
        run = await find_todays_run(draft, today)
    except httpx.HTTPError as error:
        logger.warning("%s: its latest load not read: %r", draft.name, error)
        return False
    return run is not None and not run.has_ended()
