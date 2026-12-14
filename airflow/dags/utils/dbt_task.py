# a dbt command as an airflow task: what the dags that run dbt share
# - imported as utils.dbt_task: the dags folder is on the python path
import os

from airflow.providers.standard.operators.bash import BashOperator

# one slot, so one dbt task of the dags runs at a time: load_dataset's never meets setup_warehouse's
# - every dbt task, so a new one that alters the warehouse cannot leave it out. reset_database's drop of it too
# - created by airflow-init (docker/compose.yaml)
PUBLISH_POOL = "publish"

# the folders of the dbt-state volume, one per role: where dbt writes its target and logs (x-dbt-env in
# docker/compose.yaml)
# - env vars of the scheduler, expanded by bash, under the release's DBT_STATE_DIR

# load_dataset's builds, one load at a time
DBT_STATE_FOLDER_LOAD = "$DBT_STATE_DIR/load"

# the setup build, setup_warehouse's
DBT_STATE_FOLDER_SETUP_BUILD = "$DBT_STATE_DIR/setup-build"

# any dbt command that names no folder, a person's or the dbt extension's: DBT_ENGINE_TARGET_PATH and
# DBT_ENGINE_LOG_PATH
DBT_STATE_FOLDER_INTERACTIVE = "$DBT_STATE_DIR/interactive"


def make_dbt_task(
    task_id: str, command: str, dbt_state_output_folder: str, dbt_vars: str = "", **kwargs
) -> BashOperator:
    # command: the dbt command without dbt, such as "build --select ...", templated by airflow
    # dbt_state_output_folder: where dbt writes its target and logs, one of the DBT_STATE_FOLDER_* of the dag's role
    # dbt_vars: the --vars of a load (load_dataset), empty otherwise
    # - every dbt task of a dag passes the same, so they share one parse in the dag's folder
    # kwargs: any other BashOperator argument, such as trigger_rule
    # - in the publish pool (PUBLISH_POOL), as every dbt task
    # - dbt reads the project from the folder it runs in (DBT_PROJECT_DIR: docker/Dockerfile), so a new or
    #   changed model or test reaches the next run at once
    folders = f"--target-path {dbt_state_output_folder}/target --log-path {dbt_state_output_folder}/logs"
    return BashOperator(
        task_id=task_id,
        bash_command=" ".join(part for part in ["dbt", command, dbt_vars, folders] if part),
        cwd=os.environ["DBT_PROJECT_DIR"],
        pool=PUBLISH_POOL,
        **kwargs,
    )


def check_connection(dbt_state_output_folder: str) -> BashOperator:
    # dbt debug: the profile and the connection, before a build
    # - --connection: without it debug also wants git, which the image does not have
    # - its own function: debug takes no --target-path, so make_dbt_task's folders do not fit it. only its logs
    # - in the publish pool, as every dbt task, though it writes nothing to the database
    return BashOperator(
        task_id="check_connection",
        bash_command=f"dbt debug --connection --log-path {dbt_state_output_folder}/logs",
        cwd=os.environ["DBT_PROJECT_DIR"],
        pool=PUBLISH_POOL,
    )
