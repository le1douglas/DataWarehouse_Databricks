# dev only, started by hand: the warehouse back to new, empty and set up, so it can be loaded again from the files
# - refuses outside the dev catalog (utils.dev_reset.reset), and while a run of load_dataset is queued or running
# - drops every table and view of dev's dw_ schemas: everything in them is lost, bronze and ctl_loads too
# - keeps the schemas and the landing volumes, the bundle's, with their files
# - then a run of setup_warehouse, waited for: its ddl and the setup build make every relation again, empty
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
    # in the publish pool, so no dbt task of a load runs while the warehouse is dropped
    @task(pool=PUBLISH_POOL)
    def drop_relations() -> None:
        reset.assert_dev("the warehouse is reset")
        # a load between two of its tasks holds no pool slot: refused, not waited for
        active = get_current_context()["ti"].get_dr_count(dag_id=_LOAD_DAG_ID, states=["queued", "running"])
        if active:
            raise AirflowFailException(f"{active} run(s) of {_LOAD_DAG_ID} queued or running: the reset is refused")
        reset.reset_warehouse()

    # every relation of the empty warehouse, as in a new catalog. the reset fails when it does
    set_up = TriggerDagRunOperator(
        task_id="set_up",
        trigger_dag_id="setup_warehouse",
        wait_for_completion=True,
        poke_interval=10,
    )

    drop_relations() >> set_up


reset_database()
