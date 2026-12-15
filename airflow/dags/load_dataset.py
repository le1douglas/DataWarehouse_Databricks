# the load dag, load_dataset, started with the dataset and the file to load: by hand for a file put in the landing
# volume, or by a webapp's Submit, with its draft, which the run moves to the landing volume first
# - ingest writes the file to bronze, dbt audits the load, and only an accepted load is published to silver and gold
# - each step writes the load's state to dw_control.ctl_loads. no dbt build of a load reads it: it gets the load_id
#   as a var. only the ctl_failures views read it
# - every run ends its load
# - each state write is a task run on the step's outcome: a load stays open only if that task fails, retries included
# - a load left open blocks no other load, only the same file sent again (ingest_file._refuse_seen)
# - audit and publish are one dbt build each: which model or test failed is in the task's log
from datetime import timedelta
from uuid import uuid7

from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import Param, TriggerRule, dag, get_current_context, task
from utils.control import ctl_loads
from utils.datasets import list_datasets
from utils.dbt_task import DBT_STATE_FOLDER_LOAD, make_dbt_task
from utils.drafts import drafts
from utils.failures_feedback import failures_report
from utils.ingestion import ingest_file

# the run's load_id, to dbt as a var: staging selects only that load (macros/is_selected_load.sql)
# - a var changes dbt's parse, so the load's folder parses the whole project again once per load: a few seconds
# - rendered by airflow into the command, so the task's rendered template shows the uuid
# - quoted, so yaml reads the uuid as text. not an f-string: the braces stay as written
_DBT_LOAD_VAR = "--vars \"{load_id: '{{ ti.xcom_pull(task_ids='make_load_id') }}'}\""


# a state write is a task of its own, retried: a database blip delays it, it does not leave the load open
_RECORD_RETRIES = {"retries": 3, "retry_delay": timedelta(seconds=30)}


@dag(
    dag_id="load_dataset",
    schedule=None,
    catchup=False,
    # one load at a time, of any dataset: the dbt builds share one folder, and the staging view holds the load from
    # audit to publish
    max_active_runs=1,
    # a new airflow database starts it unpaused: a paused dag queues every load, the webapps' too, until it gives up
    is_paused_upon_creation=False,
    # no retries: a failed run ends its load, the file is sent again as a new load
    default_args={"retries": 0},
    tags=["load"],
    params={
        # the name gives the bronze table (brnz_<dataset>) and the dbt models (stg_, slvr_<dataset>)
        "dataset": Param(type="string", enum=list_datasets(), description="the dataset the file belongs to"),
        # a file in the dataset's landing volume, /Volumes/<catalog>/dw_landing/<dataset>/: its name alone, where a
        # person put it, or where move_draft puts the draft
        # - ingest refuses a name that is not a bare file name (utils/ingestion/landing.py)
        "landing_file_name": Param(
            type="string",
            minLength=1,
            description="the file's name in the dataset's landing volume, such as 2026-12-13_batches.csv",
        ),
        # a webapp's draft, <dataset>/<draft>.csv in the work-in-progress volume: moved to landing_file_name first.
        # none for a file put in the landing volume by hand
        "draft": Param(
            None,
            type=["null", "string"],
            description="a webapp's draft to move to the landing volume first, such as morning. empty for a file there",
        ),
    },
)
def load_dataset():
    @task
    def make_load_id() -> str:
        # a uuid v7, time ordered: a load's rows sit together in bronze's files, so a read by load_id skips the rest
        return str(uuid7())

    @task
    def move_draft() -> None:
        # a webapp's draft to the landing volume, then deleted (utils/drafts/drafts.py). nothing without a draft
        # - a failure, no draft or a copy that does not match it, fails the run before ingest: no load is recorded,
        #   and the draft stays as it was
        params = get_current_context()["params"]
        if params["draft"]:
            drafts.move(params["dataset"], params["draft"], params["landing_file_name"])

    @task
    def ingest(load_id: str) -> None:
        # the file to bronze and its landed row in ctl_loads, or refused_at_ingest with no rows
        # - a csv file in the dataset's landing volume, read by the warehouse
        params = get_current_context()["params"]
        ingest_file.ingest(params["dataset"], load_id, params["landing_file_name"])

    # the staging view of the load and every data test of it
    # - any failure, a data test or a dbt error, refuses the whole load: the file is fixed and sent again
    # - what failed is in dw_control.ctl_failures__rows and ctl_failures__load
    # - params.dataset is one of list_datasets: airflow checks the params when the run starts
    # - the view keeps the load_id until the next audit: publish reads it from there
    audit = make_dbt_task("audit", "build --select stg_{{ params.dataset }}", DBT_STATE_FOLDER_LOAD, _DBT_LOAD_VAR)

    # each state write is a task run on the step's outcome, not a callback
    # - a task is kept in airflow's database: after a crash or a restart it still runs, a callback may never run
    # - a step whose process died is failed by airflow, so its load is still ended
    @task(**_RECORD_RETRIES)
    def accepted(load_id: str) -> None:
        ctl_loads.record(load_id, "accepted")

    # one_failed: audit failed, or a step before it did (upstream_failed)
    # - ingest refused the file or failed before landing it: no landed load, nothing to end
    # - ingest landed it but its task did not end well: the load is refused, the file sent again
    @task(trigger_rule=TriggerRule.ONE_FAILED, **_RECORD_RETRIES)
    def refused(load_id: str) -> None:
        ctl_loads.record(load_id, "refused")

    # silver takes the accepted load from the staging view, then gold is built on it
    # - the same var as audit, so this build parses nothing again
    # - a failure fails the load: silver may hold it already, so a person looks before the file is sent again
    # - gold's keys are declared by each table's build. a rebuilt table drops the foreign keys pointing at it, and the
    #   tables that hold them are on top of it, so rebuilt here too. one that fails keeps its old rows without those
    #   keys, until it next builds
    publish = make_dbt_task(
        "publish",
        "build --select slvr_{{ params.dataset }}+",
        DBT_STATE_FOLDER_LOAD,
        _DBT_LOAD_VAR,
    )

    @task(**_RECORD_RETRIES)
    def published(load_id: str) -> None:
        ctl_loads.record(load_id, "published")

    # one_failed: publish failed, or a step before it did
    # - a load that was never accepted gets no failed row (ctl_loads.record): refused ends it
    @task(trigger_rule=TriggerRule.ONE_FAILED, **_RECORD_RETRIES)
    def failed(load_id: str) -> None:
        ctl_loads.record(load_id, "failed")

    # what the load sends back to the webapp that sent its file, as the xcom return_value
    # (.scratch/report-failures/spec.md)
    # - all_done: after every task that ends the load, whatever their outcome, so it reads the state the run ended with
    # - the retries of the state writes: a database blip delays it. still failing, the run has no report
    # - multiple_outputs off: airflow infers it from a dict's annotation, and would push each key as an xcom of its own
    @task(trigger_rule=TriggerRule.ALL_DONE, multiple_outputs=False, **_RECORD_RETRIES)
    def report_failures(load_id: str) -> failures_report.FailuresReport:
        return failures_report.make_report(load_id)

    # the run's outcome: airflow judges a run by its last tasks
    # - report_failures succeeds whatever the load's outcome: alone, a refused load would make the run succeed
    # - upstream_failed when published did not run or failed, so the run fails
    load_published = EmptyOperator(task_id="load_published")

    # make_load_id first: ingest and every state write need the load_id. the draft moved before ingest reads it
    # - refused also follows accepted: a load whose accepted could not be written is refused, not left open
    # - the last tasks: load_published, which decides the run's outcome, and report_failures
    load_id = make_load_id()
    accepted_load = accepted(load_id)
    published_load = published(load_id)
    refused_load = refused(load_id)
    failed_load = failed(load_id)
    move_draft() >> ingest(load_id) >> audit >> accepted_load >> publish >> published_load >> load_published
    [audit, accepted_load] >> refused_load
    publish >> failed_load
    [published_load, refused_load, failed_load] >> report_failures(load_id)


load_dataset()
