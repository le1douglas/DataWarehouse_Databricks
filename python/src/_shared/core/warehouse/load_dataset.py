"""A draft into the warehouse: a run of the Databricks job load_dataset (databricks_api.py).

What the web apps know of a load, and nothing of the page that shows it:
- the run started with the dataset and the draft, whose table in the web apps' database the load reads itself
  (databricks/src/load_dataset/ingest/ingest_lakebase.py), and whether it may replace silver's rows
- started only, never read again: a draft that passed its check at Submit is assumed published, and a load that is
  not is the engineer's to look into, in the job's runs
- in a thread, as the client blocks. DatabricksApiError: not reached, or refused
"""

import asyncio

from _shared.core.warehouse import databricks_api

JOB_NAME = "load_dataset"
# the job's source of a draft: its table in the web apps' database (databricks/resources/load_dataset.job.yml)
SOURCE = "lakebase"


async def start_run(dataset: str, draft: str, allow_overwrite: bool) -> int:
    """Starts a run of load_dataset on the draft, and returns its id.

    - allow_overwrite: its rows replace the ones silver has for the same day and position. False: a row silver has
      refuses the load
    """
    parameters = _get_parameters(dataset, draft) | {"allow_overwrite": str(allow_overwrite).lower()}
    return await asyncio.to_thread(databricks_api.start_job, JOB_NAME, parameters)


def _get_parameters(dataset: str, draft: str) -> dict[str, str]:
    """The job's parameters that name the draft (databricks/resources/load_dataset.job.yml)."""
    return {"dataset": dataset, "source": SOURCE, "source_name": draft}
