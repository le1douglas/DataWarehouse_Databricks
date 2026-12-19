"""Databricks' REST APIs, through its SDK: a file of a landing volume looked up or read (the Files API), and a query on
the SQL warehouse (the Statement Execution API). The one client of the web apps (landing_files.py, rooms.py).

- sync: every call blocks until its answer. an async caller runs it in a thread (asyncio.to_thread); a sync one in the
  event loop holds it meanwhile
- the SDK signs in with the service principal of the environment's DATABRICKS_* variables, renews its token, and tries
  a call again when it is throttled (429), unavailable or not reached, for RETRY_TIMEOUT seconds
- DatabricksApiError from every call: whatever went wrong, in one error
"""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache

from databricks.sdk import WorkspaceClient
from databricks.sdk.config import Config
from databricks.sdk.errors import NotFound
from databricks.sdk.service.sql import ExecuteStatementRequestOnWaitTimeout, StatementState

from _shared.settings import CATALOG, SQL_WAREHOUSE_ID

# seconds a call is tried again for, where the SDK's own default is 300: a page waits for it
RETRY_TIMEOUT = 60
# seconds a query may take, the start of a stopped warehouse included: the most the API waits in one call
QUERY_TIMEOUT = 50


class DatabricksApiError(RuntimeError):
    """Databricks could not be reached, or refused or failed the call: its message says why."""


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


@cache
def _get_client() -> WorkspaceClient:
    """The client, made at the first call and kept: its token and its connections serve every call after."""
    return WorkspaceClient(config=Config(retry_timeout_seconds=RETRY_TIMEOUT))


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
