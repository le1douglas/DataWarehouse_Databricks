# the rows of a reference model, ref_<name> in dw_silver, such as ref_rooms: started by a webapp the first time a page
# needs them, through the REST API
# - the xcom return_value of the task get_rows: a list of rows, each a column → its value as text
# - it only reads: any number of runs at once, and during a load
# - the retries are here, not in the webapp: it starts one run and waits for its end
from datetime import datetime, timedelta

from airflow.sdk import Param, dag, get_current_context, task
from utils.reference_data.reference_data import list_references, read_reference_rows


@dag(
    dag_id="get_reference_data",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    # a paused dag queues the webapp's run forever: its page would wait until it gives up
    is_paused_upon_creation=False,
    # a warehouse blip delays the webapp's page, it does not fail it. within its wait, READ_TIMEOUT
    # (python/src/_shared/core/warehouse/rooms.py)
    default_args={"retries": 3, "retry_delay": timedelta(seconds=10)},
    tags=["webapps"],
    params={
        "reference": Param(type="string", enum=list_references(), description="the ref_ model whose rows to get"),
    },
)
def get_reference_data():
    @task
    def get_rows() -> list[dict[str, str | None]]:
        reference = get_current_context()["params"]["reference"]
        rows = read_reference_rows(reference)
        print(f"{reference}: {len(rows)} rows")
        return rows

    get_rows()


get_reference_data()
