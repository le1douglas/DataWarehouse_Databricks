"""A file into the warehouse: a run of Airflow's DAG load_dataset (airflow_api.py), and the report it ends with.

What the web apps know of a load, and nothing of the page that shows it:
- the run started with the dataset and the file, relative to the user files folder (load_dataset.py's params)
- the run only in Airflow, nothing kept here: a file's latest run found by its path (find_latest_run)
- one call each, no waiting: whoever shows the run looks at it as often as it likes (get_run, read_steps), then
  reads its report once it has ended (read_report)
- its steps (load_step.py), from its tasks' states
- its report, the XCom return_value of report_failures (.scratch/report-failures/spec.md), as Airflow sent it
"""

from pathlib import Path

from _shared.core.warehouse.airflow_api import AirflowDag, DagRun
from _shared.core.warehouse.load_step import LoadStep, read_load_steps
from _shared.settings import USER_FILES_MOUNT

DAG = AirflowDag("load_dataset")
# the task whose XCom return_value is the load's report
REPORT_TASK_ID = "report_failures"
# the state of a load that reached silver and gold (dw_control.ctl_loads)
PUBLISHED_STATE = "published"


async def start_run(dataset: str, path: Path) -> str:
    """Starts a run of load_dataset on the file at path, in the user files folder, and returns its id."""
    return await DAG.start_run({"dataset": dataset, "file_path": _get_file_path(path)})


async def find_latest_run(path: Path) -> DagRun | None:
    """The latest run of the file at path, in the user files folder, whatever its state. None when it has none.

    - found by its conf, a substring: the file's path, which no other file's contains, as the day comes after the
      dataset's folder
    """
    return await DAG.find_latest_run(conf_contains=_get_file_path(path))


async def get_run(run_id: str) -> DagRun:
    """The run as it stands."""
    return await DAG.get_run(run_id)


async def read_steps(run: DagRun) -> tuple[LoadStep, ...]:
    """The load's steps, in order, from the run's state and its tasks' states."""
    return read_load_steps(run.state, await DAG.get_task_states(run.run_id))


async def read_report(run_id: str) -> dict | None:
    """The report of a run that has ended. None when it ended with no report: report_failures failed, Airflow's log
    says why."""
    return await DAG.read_xcom(run_id, REPORT_TASK_ID)


def is_published(report: dict) -> bool:
    """Whether the report is of a load that reached silver and gold."""
    return report["state"] == PUBLISHED_STATE


def _get_file_path(path: Path) -> str:
    """The file's path as the run's conf has it: relative to the user files folder, such as
    grosens_readings/2026-12-15-grosens.csv."""
    return path.relative_to(USER_FILES_MOUNT).as_posix()
