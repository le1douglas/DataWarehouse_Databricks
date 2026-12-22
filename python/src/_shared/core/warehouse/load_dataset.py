"""A walk into the warehouse: a run of the Databricks job load_dataset (databricks_api.py).

What the web apps know of a load, and nothing of the page that shows it:
- the run started with the dataset and the walk, whose table in the web apps' database the load reads itself
  (databricks/src/load_dataset/ingest/ingest_lakebase.py), and whether it may replace silver's rows
- the run only in Databricks, nothing kept here: a walk's latest run found by its parameters (find_latest_run)
- one call each, no waiting: whoever shows the run looks at it as often as it likes (get_run)
- its steps (load_step.py), from its tasks' states
- how it ended (load_outcome.py), from the warehouse's views, by its id, the load's load_id
- every call in a thread, as the client blocks. DatabricksApiError: not reached, or refused
"""

import asyncio
from datetime import datetime

from _shared.core.warehouse import databricks_api
from _shared.core.warehouse.databricks_api import JobRun

JOB_NAME = "load_dataset"
# the job's source of a walk: its table in the web apps' database (databricks/resources/load_dataset.job.yml)
SOURCE = "lakebase"


async def start_run(dataset: str, walk: str, allow_overwrite: bool) -> int:
    """Starts a run of load_dataset on the walk, and returns its id.

    - allow_overwrite: its rows replace the ones silver has for the same day and position. False: a row silver has
      refuses the load
    """
    parameters = _get_parameters(dataset, walk) | {"allow_overwrite": str(allow_overwrite).lower()}
    return await asyncio.to_thread(databricks_api.start_job, JOB_NAME, parameters)


async def find_latest_run(dataset: str, walk: str, since: datetime) -> JobRun | None:
    """The latest run of the walk started since the moment, whatever its state. None when it has none."""
    parameters = _get_parameters(dataset, walk)
    return await asyncio.to_thread(databricks_api.find_latest_job_run, JOB_NAME, parameters, since)


async def get_run(run_id: int) -> JobRun:
    """The run as it stands."""
    return await asyncio.to_thread(databricks_api.get_job_run, run_id)


def _get_parameters(dataset: str, walk: str) -> dict[str, str]:
    """The job's parameters that name the walk (databricks/resources/load_dataset.job.yml)."""
    return {"dataset": dataset, "source": SOURCE, "source_name": walk}
