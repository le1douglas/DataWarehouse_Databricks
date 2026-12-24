"""Every call blocks: an async caller runs it in a thread (asyncio.to_thread)."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache

import requests
from databricks.sdk import WorkspaceClient
from databricks.sdk.config import Config
from databricks.sdk.service.sql import ExecuteStatementRequestOnWaitTimeout, StatementParameterListItem, StatementState

from _shared.settings import CATALOG, SQL_WAREHOUSE_ID

# the SDK's default is 300: a page waits for it
RETRY_TIMEOUT = 60
# the start of a stopped warehouse included
QUERY_TIMEOUT = 50


class DatabricksApiError(RuntimeError): ...


@dataclass(frozen=True)
class DatabaseLogin:
    """The password is a token, valid an hour, for opening only."""

    host: str
    user: str
    password: str


def start_job(name: str, parameters: dict[str, str]) -> int:
    """The same idempotency token on each try: the SDK does not try again a start that timed out, so it is tried
    once more here."""
    token = str(uuid.uuid4())
    with _raising_one_error():
        client, job_id = _get_client(), _find_job_id(name)
        try:
            started = client.jobs.run_now(job_id, job_parameters=parameters, idempotency_token=token)
        except requests.Timeout:
            started = client.jobs.run_now(job_id, job_parameters=parameters, idempotency_token=token)
        return started.response.run_id


def query(statement: str, layer: str | None, parameters: dict[str, str] | None = None) -> list[dict[str, str | None]]:
    """layer: the schema of the tables named without one, such as silver. None: the statement names each in full.

    Only the first chunk of a result is read: a result of more raises.
    """
    with _raising_one_error():
        response = _get_client().statement_execution.execute_statement(
            statement,
            SQL_WAREHOUSE_ID,
            catalog=CATALOG,
            schema=None if layer is None else f"{CATALOG}_{layer}",
            parameters=[
                StatementParameterListItem(name=name, value=value) for name, value in (parameters or {}).items()
            ],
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
    # None for a result without rows
    return [dict(zip(columns, row, strict=True)) for row in response.result.data_array or []]


def read_file(path: str) -> bytes:
    with _raising_one_error():
        return _get_client().files.download(path).contents.read()


def make_database_login(endpoint: str) -> DatabaseLogin:
    with _raising_one_error():
        client = _get_client()
        return DatabaseLogin(
            host=client.postgres.get_endpoint(endpoint).status.hosts.host,
            user=client.config.client_id,
            password=client.postgres.generate_database_credential(endpoint=endpoint).token,
        )


@cache
def _get_client() -> WorkspaceClient:
    return WorkspaceClient(config=Config(retry_timeout_seconds=RETRY_TIMEOUT))


@cache
def _find_job_id(name: str) -> int:
    """The bundle names it [<catalog>] <name>, such as [dev] load_dataset."""
    full_name = f"[{CATALOG}] {name}"
    job_ids = [job.job_id for job in _get_client().jobs.list(name=full_name)]
    if len(job_ids) != 1:
        raise DatabricksApiError(f"{len(job_ids)} jobs are named {full_name}, not one")
    return job_ids[0]


@contextmanager
def _raising_one_error() -> Iterator[None]:
    """OSError: the API's errors, the network's, and the SDK's timeout. ValueError: the sign-in refused or missing."""
    try:
        yield
    except (OSError, ValueError) as error:
        raise DatabricksApiError(str(error)) from error
