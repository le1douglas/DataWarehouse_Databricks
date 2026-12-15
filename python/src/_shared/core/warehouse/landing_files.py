"""A draft's submitted file in the landing volume, asked of Airflow: the web apps never reach Databricks.

- the DAGs find_landing_file and restore_draft (airflow/dags), each run waited for to its end, its XCom a yes or no,
  never the file
- the file: <dataset>/<day>-<draft>.csv in the landing volume (get_submitted_file_name), put there by load_dataset's
  first task, which moves the draft
"""

from _shared.core.warehouse.airflow_api import AirflowDag

_FIND_DAG = AirflowDag("find_landing_file")
_FIND_TASK_ID = "find_file"
_RESTORE_DAG = AirflowDag("restore_draft")
_RESTORE_TASK_ID = "restore"
# the most a call waits for its run's end, the DAG's retries included
TIMEOUT = 120.0


async def is_there(dataset: str, landing_file_name: str) -> bool:
    """Whether the dataset's landing volume has the file: asked at Submit, before it overwrites the day's file.

    - RuntimeError, TimeoutError, httpx.HTTPError: not known (AirflowDag.run_to_end)
    """
    conf = {"dataset": dataset, "landing_file_name": landing_file_name}
    return bool(await _FIND_DAG.run_to_end(conf, _FIND_TASK_ID, TIMEOUT))


def restore_draft(dataset: str, draft: str, landing_file_name: str) -> bool:
    """The file copied back by Airflow as the draft, <WORK_IN_PROGRESS_MOUNT>/<dataset>/<draft>.csv, replacing it:
    True. No such file: nothing copied, False. A sync call, waited for, as the draft is read where it is missing
    (WorkInProgressCsv._create).

    - RuntimeError, TimeoutError, httpx.HTTPError: not known, nothing copied (AirflowDag.run_to_end)
    """
    conf = {"dataset": dataset, "draft": draft, "landing_file_name": landing_file_name}
    return bool(_RESTORE_DAG.run_to_end_blocking(conf, _RESTORE_TASK_ID, TIMEOUT))
