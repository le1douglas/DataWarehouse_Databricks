# every relation of the warehouse built: started by the setup scripts after up (docker/setup/setup_common.ps1), and
# by hand after a seed or a model changes
# - first the ddl: the tables python writes and dbt does not create, bronze's and ctl_loads, if they do not exist
#   (utils/warehouse_setup/sql/create_tables.sql). the catalog and its schemas are there before: the owner and the
#   bundle make them (databricks_bundle/README.md)
# - then the setup build (data_build_tool/selectors.yml): the seeds, every model and elementary's tables, without the
#   data tests of a load. silver and gold are created empty, or keep what they hold
# - in the publish pool, as every dbt task, so it never meets a load's or refresh_gold's dbt task. still never run it
#   during a load: between audit and publish it would rebuild staging without the load
import os
from datetime import datetime

from airflow.providers.databricks.operators.databricks_sql import DatabricksSqlOperator
from airflow.sdk import dag
from utils.dbt_task import DBT_STATE_FOLDER_SETUP_BUILD, PUBLISH_POOL, check_connection, make_dbt_task


@dag(
    dag_id="setup_warehouse",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    # one setup at a time: its builds share one folder, DBT_STATE_FOLDER_SETUP_BUILD
    max_active_runs=1,
    # a new airflow database starts it unpaused: the setup script triggers it right after up
    is_paused_upon_creation=False,
    # a failed setup is looked at before it runs again
    default_args={"retries": 0},
    tags=["setup"],
)
def setup_warehouse():
    # the connection first, so a wrong profile or a warehouse out of reach fails here, before any write
    connection_checked = check_connection(DBT_STATE_FOLDER_SETUP_BUILD)

    # - airflow's connection databricks_default (docker/compose.yaml), in the environment's catalog, as dbt's
    # - the file is a template, read from the dags folder. one statement at a time: the warehouse runs one per request
    # - in the publish pool, as every task that writes to the warehouse
    tables_created = DatabricksSqlOperator(
        task_id="create_tables",
        sql="utils/warehouse_setup/sql/create_tables.sql",
        split_statements=True,
        catalog=os.environ["DBT_CATALOG"],
        pool=PUBLISH_POOL,
    )

    setup_built = make_dbt_task("setup_build", "build --selector setup", DBT_STATE_FOLDER_SETUP_BUILD)

    connection_checked >> tables_created >> setup_built


setup_warehouse()
