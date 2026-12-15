# whether a file is in a dataset's landing volume: started by a webapp at Submit, to ask before it overwrites the
# day's file, through the REST API
# - the xcom return_value of the task find_file: true or false, never the file
# - asked of the volume itself: airflow's run history is no evidence of a file, as a run can fail before writing it,
#   a file can be removed by hand, and the history can be cleaned
# - it only reads, through the files api: any number of runs at once, during a load too, and no sql warehouse
# - the retries are here, not in the webapp: it starts one run and waits for its end
from datetime import datetime, timedelta

from airflow.sdk import Param, dag, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException
from utils.datasets import list_datasets
from utils.ingestion import landing
from utils.ingestion.refused_at_ingest import RefusedAtIngest


@dag(
    dag_id="find_landing_file",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    # a paused dag queues the webapp's run forever: its Submit would wait until it gives up
    is_paused_upon_creation=False,
    # a workspace blip delays the webapp's Submit, it does not fail it
    default_args={"retries": 3, "retry_delay": timedelta(seconds=10)},
    tags=["webapps"],
    params={
        "dataset": Param(type="string", enum=list_datasets(), description="the dataset to look in"),
        "landing_file_name": Param(
            type="string",
            minLength=1,
            description="the file's name in the dataset's landing volume, such as 2026-12-15-morning.csv",
        ),
    },
)
def find_landing_file():
    @task
    def find_file() -> bool:
        params = get_current_context()["params"]
        # a name that is not a bare one: at once, a retry would refuse it again
        try:
            path = landing.get_path(params["dataset"], params["landing_file_name"])
        except RefusedAtIngest as refusal:
            raise AirflowFailException(str(refusal)) from refusal
        found = landing.get_size(path) is not None
        print(f"{path}: {'there' if found else 'not there'}")
        return found

    find_file()


find_landing_file()
