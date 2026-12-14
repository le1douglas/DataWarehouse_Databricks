# dev only, started by hand: the warehouse back to new, empty and set up, so it can be loaded again from the files
# - refuses outside dev (utils.dev_reset.reset), and while a run of load_dataset is queued or running
# - drops and creates the warehouse database: everything in it is lost, bronze and ctl_loads too, and every connection
#   to it closes, excel's and vs code's too
# - then its ddl, from the mounted repo, and a run of setup_warehouse, waited for
# - the webapps read bronze's columns only as they start: restart them when the ddl changed those
from datetime import datetime

from airflow.providers.standard.operators.trigger_dagrun import TriggerDagRunOperator
from airflow.sdk import dag, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException
from utils.dbt_task import PUBLISH_POOL
from utils.dev_reset import reset

# the load dag: the reset refuses while one of its runs is queued or running
_LOAD_DAG_ID = "load_dataset"


@dag(
    dag_id="reset_database",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    # a drop either runs or fails: nothing to retry
    default_args={"retries": 0},
    tags=["dev"],
)
def reset_database():
    # in the publish pool, so no dbt task of a load runs while the database is dropped
    @task(pool=PUBLISH_POOL)
    def drop_and_create() -> None:
        reset.assert_dev("the database is reset")
        # a load between two of its tasks holds no pool slot: refused, not waited for
        active = get_current_context()["ti"].get_dr_count(dag_id=_LOAD_DAG_ID, states=["queued", "running"])
        if active:
            raise AirflowFailException(f"{active} run(s) of {_LOAD_DAG_ID} queued or running: the reset is refused")
        reset.reset_database()

    # every relation of the empty warehouse, as on a new database. the reset fails when it does
    set_up = TriggerDagRunOperator(
        task_id="set_up",
        trigger_dag_id="setup_warehouse",
        wait_for_completion=True,
        poke_interval=10,
    )

    drop_and_create() >> set_up


reset_database()
