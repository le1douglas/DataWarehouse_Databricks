"""A file into the warehouse: a run of the Databricks job load_dataset (databricks_api.py), and the report it ends with.

What the web apps know of a load, and nothing of the page that shows it:
- the run started with the dataset and its file's name in the landing volume, where the file is already
- the run only in Databricks, nothing kept here: a file's latest run of the day found by its parameters
  (find_latest_run)
- one call each, no waiting: whoever shows the run looks at it as often as it likes (get_run), then reads its report
  once it has ended (read_report)
- its steps (load_step.py), from its tasks' states
- its report, what the notebook of the task report_failures hands back
  (databricks/src/load_dataset/report_failures/failures_report.py)
- every call in a thread, as the client blocks. DatabricksApiError: not reached, or refused
"""

import asyncio
import json
from datetime import datetime

from _shared.core.warehouse import databricks_api
from _shared.core.warehouse.databricks_api import JobRun

JOB_NAME = "load_dataset"
# the task whose notebook hands the load's report back
REPORT_TASK = "report_failures"
# the state of a load that reached silver and gold (control.ctl_loads)
PUBLISHED_STATE = "published"


async def start_run(dataset: str, landing_file_name: str) -> int:
    """Starts a run of load_dataset on the file of the landing volume, and returns its id."""
    return await asyncio.to_thread(databricks_api.start_job, JOB_NAME, _get_parameters(dataset, landing_file_name))


async def find_latest_run(dataset: str, landing_file_name: str, since: datetime) -> JobRun | None:
    """The latest run of the file started since the moment, whatever its state. None when it has none."""
    parameters = _get_parameters(dataset, landing_file_name)
    return await asyncio.to_thread(databricks_api.find_latest_job_run, JOB_NAME, parameters, since)


async def get_run(run_id: int) -> JobRun:
    """The run as it stands."""
    return await asyncio.to_thread(databricks_api.get_job_run, run_id)


async def read_report(run: JobRun) -> dict | None:
    """The report of a run that has ended. None when it ended with no report: report_failures failed or never ran,
    the run's page in Databricks says why."""
    if run.task_states.get(REPORT_TASK) != "SUCCESS":
        return None
    result = await asyncio.to_thread(databricks_api.read_notebook_result, run.task_run_ids[REPORT_TASK])
    return None if result is None else json.loads(result)


def is_published(report: dict) -> bool:
    """Whether the report is of a load that reached silver and gold."""
    return report["state"] == PUBLISHED_STATE


def _get_parameters(dataset: str, landing_file_name: str) -> dict[str, str]:
    """The job's parameters (databricks/resources/load_dataset.job.yml)."""
    return {"dataset": dataset, "landing_file_name": landing_file_name}
