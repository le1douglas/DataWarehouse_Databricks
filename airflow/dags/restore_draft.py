# a webapp's draft made again from its submitted file: started by a webapp whose draft is missing, after its Submit
# moved it, through the REST API
# - the file of the day in the landing volume, landing_file_name, copied back as <dataset>/<draft>.csv in the
#   work-in-progress volume, replacing it (utils/drafts/drafts.py)
# - the xcom return_value of the task restore: true when copied, false when no such file, so the webapp makes the
#   draft new, as on a new day. never the file
# - it reads the landing volume and writes the draft only: during a load too, no sql warehouse
# - the retries are here, not in the webapp: it starts one run and waits for its end
from datetime import datetime, timedelta

from airflow.sdk import Param, dag, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException
from utils.datasets import list_datasets
from utils.drafts import drafts
from utils.ingestion.refused_at_ingest import RefusedAtIngest


@dag(
    dag_id="restore_draft",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    # a paused dag queues the webapp's run forever: its page would wait until it gives up
    is_paused_upon_creation=False,
    # a workspace blip delays the webapp's page, it does not fail it
    default_args={"retries": 3, "retry_delay": timedelta(seconds=10)},
    tags=["webapps"],
    params={
        "dataset": Param(type="string", enum=list_datasets(), description="the dataset of the draft"),
        "draft": Param(type="string", minLength=1, description="the draft's name, such as morning"),
        "landing_file_name": Param(
            type="string",
            minLength=1,
            description="the draft's file of today in the landing volume, such as 2026-12-15-morning.csv",
        ),
    },
)
def restore_draft():
    @task
    def restore() -> bool:
        params = get_current_context()["params"]
        # a name that is not a bare one: at once, a retry would refuse it again
        try:
            return drafts.restore(params["dataset"], params["draft"], params["landing_file_name"])
        except (ValueError, RefusedAtIngest) as refusal:
            raise AirflowFailException(str(refusal)) from refusal

    restore()


restore_draft()
