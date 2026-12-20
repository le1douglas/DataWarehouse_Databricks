"""Databricks' REST APIs, through its SDK: a file of a landing volume looked up, read or written (the Files API), a
query on the SQL warehouse (the Statement Execution API), a job's runs started, looked at and read (the Jobs API), and
the login of the web apps' own database (the Postgres API). The one client of the web apps (landing_files.py, rooms.py,
load_dataset.py, core/database/lakebase.py).

- sync: every call blocks until its answer. an async caller runs it in a thread (asyncio.to_thread); a sync one in the
  event loop holds it meanwhile
- the SDK signs in with the service principal of the environment's DATABRICKS_* variables, renews its token, and tries
  a call again when it is throttled (429), unavailable or not reached, for RETRY_TIMEOUT seconds
- DatabricksApiError from every call: whatever went wrong, in one error
- what a run's end means is the caller's: a failed run is a state like any other, never raised here
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from io import BytesIO

import requests
from databricks.sdk import WorkspaceClient
from databricks.sdk.config import Config
from databricks.sdk.errors import NotFound
from databricks.sdk.service import jobs
from databricks.sdk.service.sql import ExecuteStatementRequestOnWaitTimeout, StatementState

from _shared.settings import CATALOG, SQL_WAREHOUSE_ID

# seconds a call is tried again for, where the SDK's own default is 300: a page waits for it
RETRY_TIMEOUT = 60
# seconds a query may take, the start of a stopped warehouse included: the most the API waits in one call
QUERY_TIMEOUT = 50


class DatabricksApiError(RuntimeError):
    """Databricks could not be reached, or refused or failed the call: its message says why."""


@dataclass(frozen=True)
class JobRun:
    """A run of a job as Databricks last said.

    - state: QUEUED, PENDING, RUNNING, TERMINATING or TERMINATED, such as a run that waits for its turn, QUEUED
    - task_states: each task's result once it has ended, such as SUCCESS, FAILED or UPSTREAM_FAILED, and before it the
      state it is in, such as BLOCKED or RUNNING
    - task_run_ids: each task's own run, whose output is read with it
    """

    run_id: int
    state: str
    task_states: dict[str, str]
    task_run_ids: dict[str, int]

    def has_ended(self) -> bool:
        """Whether it has ended, whatever its result."""
        return self.state == jobs.RunLifecycleStateV2State.TERMINATED.value


@dataclass(frozen=True)
class DatabaseLogin:
    """What a connection to a Lakebase database is opened with. The password is a token: an hour, for opening only."""

    host: str
    user: str
    password: str


def is_file_there(path: str) -> bool:
    """Whether a file is at the path of a volume, /Volumes/…. A volume that does not exist has none either."""
    with _raising_one_error():
        try:
            _get_client().files.get_metadata(path)
        except NotFound:
            return False
        return True


def read_file(path: str) -> bytes | None:
    """The bytes of the file at the path of a volume, /Volumes/…. None when there is none, the volume's absence
    included."""
    with _raising_one_error():
        try:
            contents = _get_client().files.download(path).contents
        except NotFound:
            return None
        with contents:
            return contents.read()


def write_file(path: str, content: bytes) -> None:
    """The bytes written as the file at the path of a volume, /Volumes/…, in place of one that is there."""
    with _raising_one_error():
        _get_client().files.upload(path, BytesIO(content), overwrite=True)


def start_job(name: str, parameters: dict[str, str]) -> int:
    """Starts a run of the job with the parameters and returns its id.

    - exactly one run, however often the start is tried: each try sends the same idempotency token. the SDK does not
      try a start again that got no answer in time, as it knows nothing of the token: tried once more here
    """
    token = str(uuid.uuid4())
    with _raising_one_error():
        client, job_id = _get_client(), _find_job_id(name)
        try:
            started = client.jobs.run_now(job_id, job_parameters=parameters, idempotency_token=token)
        except requests.Timeout:
            started = client.jobs.run_now(job_id, job_parameters=parameters, idempotency_token=token)
        return started.response.run_id


def get_job_run(run_id: int) -> JobRun:
    """The run as it stands."""
    with _raising_one_error():
        run = _get_client().jobs.get_run(run_id)
    # a task tried again has an entry per try: the last one is the task's
    tasks = {task.task_key: task for task in sorted(run.tasks or [], key=lambda task: task.attempt_number or 0)}
    return JobRun(
        run_id=run_id,
        state=run.status.state.value,
        task_states={
            key: (task.state.result_state or task.state.life_cycle_state).value for key, task in tasks.items()
        },
        task_run_ids={key: task.run_id for key, task in tasks.items()},
    )


def find_latest_job_run(name: str, parameters: dict[str, str], since: datetime) -> JobRun | None:
    """The latest run of the job with these parameters started since the moment, whatever its state, queued included.
    None when there is none.

    - every run since the moment is looked through, the latest first: the API cannot filter on a parameter
    """
    with _raising_one_error():
        runs = _get_client().jobs.list_runs(job_id=_find_job_id(name), start_time_from=int(since.timestamp() * 1000))
        for run in runs:
            sent = {parameter.name: parameter.value for parameter in run.job_parameters or []}
            if parameters.items() <= sent.items():
                return get_job_run(run.run_id)
    return None


def read_notebook_result(task_run_id: int) -> str | None:
    """What the notebook of the task's run handed back as it exited. None when it handed back nothing."""
    with _raising_one_error():
        output = _get_client().jobs.get_run_output(task_run_id).notebook_output
    return None if output is None else output.result


def query(statement: str, layer: str) -> list[dict[str, str | None]]:
    """The rows of a query, each a column → its value as text, None for null. Its tables are named without a schema:
    they are the layer's, such as silver.

    - a few rows: only the first chunk of a result is read, and one of more chunks raises
    """
    with _raising_one_error():
        response = _get_client().statement_execution.execute_statement(
            statement,
            SQL_WAREHOUSE_ID,
            catalog=CATALOG,
            schema=f"{CATALOG}_{layer}",
            wait_timeout=f"{QUERY_TIMEOUT}s",
            on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CANCEL,
        )
    status = response.status
    if status.state == StatementState.CANCELED:
        raise DatabricksApiError(f"the query had not ended after {QUERY_TIMEOUT} seconds")
    if status.state != StatementState.SUCCEEDED:
        raise DatabricksApiError(status.error.message if status.error else f"the query ended {status.state}")
    if response.manifest.total_chunk_count > 1:
        raise DatabricksApiError("the query's result is larger than one chunk")
    columns = [column.name for column in response.manifest.schema.columns]
    # data_array: None for a result without rows
    return [dict(zip(columns, row, strict=True)) for row in response.result.data_array or []]


def make_database_login(endpoint: str) -> DatabaseLogin:
    """A login to the Lakebase database of the endpoint, projects/<project>/branches/<branch>/endpoints/<endpoint>, as
    the service principal."""
    with _raising_one_error():
        client = _get_client()
        return DatabaseLogin(
            host=client.postgres.get_endpoint(endpoint).status.hosts.host,
            user=client.config.client_id,
            password=client.postgres.generate_database_credential(endpoint=endpoint).token,
        )


@cache
def _get_client() -> WorkspaceClient:
    """The client, made at the first call and kept: its token and its connections serve every call after."""
    return WorkspaceClient(config=Config(retry_timeout_seconds=RETRY_TIMEOUT))


@cache
def _find_job_id(name: str) -> int:
    """The id of the environment's job, looked up at the first call and kept: the bundle names it [<catalog>] <name>,
    such as [dev] load_dataset (databricks/databricks.yml)."""
    full_name = f"[{CATALOG}] {name}"
    job_ids = [job.job_id for job in _get_client().jobs.list(name=full_name)]
    if len(job_ids) != 1:
        raise DatabricksApiError(f"{len(job_ids)} jobs are named {full_name}, not one")
    return job_ids[0]


@contextmanager
def _raising_one_error() -> Iterator[None]:
    """Every failure of a call as a DatabricksApiError.

    - OSError: the API's own errors, the network's, and the SDK's TimeoutError once it stops trying again
    - ValueError: the sign-in refused, or its variables missing
    """
    try:
        yield
    except (OSError, ValueError) as error:
        raise DatabricksApiError(str(error)) from error
