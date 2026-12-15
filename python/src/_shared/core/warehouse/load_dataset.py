"""A file into the warehouse: a run of Airflow's DAG load_dataset (airflow_api.py), and the report it ends with.

What the web apps know of a load, and nothing of the page that shows it:
- the run started with the dataset, the draft and its file's name in the landing volume (load_dataset.py's params):
  its first task moves the draft there
- the run only in Airflow, nothing kept here: a file's latest run found by its name (find_latest_run)
- one call each, no waiting: whoever shows the run looks at it as often as it likes (get_run, read_steps), then
  reads its report once it has ended (read_report)
- its steps (load_step.py), from its tasks' states
- its report, the XCom return_value of report_failures (.scratch/report-failures/spec.md), as Airflow sent it
"""

from _shared.core.warehouse.airflow_api import AirflowDag, DagRun
from _shared.core.warehouse.load_step import LoadStep, read_load_steps

DAG = AirflowDag("load_dataset")
# the task whose XCom return_value is the load's report
REPORT_TASK_ID = "report_failures"
# the state of a load that reached silver and gold (dw_control.ctl_loads)
PUBLISHED_STATE = "published"


async def start_run(dataset: str, draft: str, landing_file_name: str) -> str:
    """Starts a run of load_dataset on the draft, moved to the landing volume as landing_file_name, and returns its
    id."""
    return await DAG.start_run({"dataset": dataset, "draft": draft, "landing_file_name": landing_file_name})


async def find_latest_run(landing_file_name: str) -> DagRun | None:
    """The latest run of the file of the name, whatever its state. None when it has none.

    - found by its conf, a substring: the file's name, <day>-<draft>.csv, which names one draft's file of one day, as
      every draft name differs across the web apps
    """
    return await DAG.find_latest_run(conf_contains=landing_file_name)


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
