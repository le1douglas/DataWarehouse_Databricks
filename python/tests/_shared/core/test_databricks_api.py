import io
from types import SimpleNamespace

import pytest
from databricks.sdk.service.files import DownloadResponse
from databricks.sdk.service.jobs import BaseJob
from databricks.sdk.service.postgres import DatabaseCredential, Endpoint, EndpointHosts, EndpointStatus
from databricks.sdk.service.sql import (
    ColumnInfo,
    ResultData,
    ResultManifest,
    ResultSchema,
    StatementResponse,
    StatementState,
    StatementStatus,
)

from _shared.core import databricks_api
from _shared.core.databricks_api import DatabaseLogin, DatabricksApiError

SUCCEEDED = StatementStatus(state=StatementState.SUCCEEDED)
SCHEMA = ResultSchema(columns=[ColumnInfo(name="room"), ColumnInfo(name="ph")])
MANIFEST = ResultManifest(schema=SCHEMA, total_chunk_count=1)
ENDPOINT = Endpoint(status=EndpointStatus(hosts=EndpointHosts(host="a-host")))


def _answer(monkeypatch, **services) -> None:
    monkeypatch.setattr(databricks_api, "_get_client", lambda: SimpleNamespace(**services))


def _answer_query(monkeypatch, response: StatementResponse) -> None:
    _answer(monkeypatch, statement_execution=SimpleNamespace(execute_statement=lambda *_, **__: response))


def _answer_login(monkeypatch, endpoint: Endpoint, token: str | None) -> None:
    postgres = SimpleNamespace(
        get_endpoint=lambda _: endpoint,
        generate_database_credential=lambda endpoint: DatabaseCredential(token=token),
    )
    _answer(monkeypatch, postgres=postgres, config=SimpleNamespace(client_id="a-client"))


@pytest.mark.parametrize(
    ("data", "rows"),
    [([["1.30", None]], [{"room": "1.30", "ph": None}]), (None, [])],
    ids=["a null stays None", "no rows"],
)
def test_query_returns_the_rows(monkeypatch, data, rows):
    _answer_query(
        monkeypatch, StatementResponse(status=SUCCEEDED, manifest=MANIFEST, result=ResultData(data_array=data))
    )
    assert databricks_api.query("select 1", None) == rows


@pytest.mark.parametrize(
    ("response", "missing"),
    [
        (StatementResponse(), "the query's status"),
        (StatementResponse(status=SUCCEEDED), "the result's manifest"),
        (StatementResponse(status=SUCCEEDED, manifest=ResultManifest(schema=SCHEMA)), "the result's number of chunks"),
        (StatementResponse(status=SUCCEEDED, manifest=ResultManifest(total_chunk_count=1)), "the result's schema"),
        (
            StatementResponse(status=SUCCEEDED, manifest=ResultManifest(total_chunk_count=1, schema=ResultSchema())),
            "the result's columns",
        ),
        (StatementResponse(status=SUCCEEDED, manifest=MANIFEST), "the query's result"),
    ],
)
def test_query_names_what_the_response_lacks(monkeypatch, response, missing):
    _answer_query(monkeypatch, response)
    with pytest.raises(DatabricksApiError, match=missing):
        databricks_api.query("select 1", None)


def test_read_file_returns_the_contents(monkeypatch):
    _answer(monkeypatch, files=SimpleNamespace(download=lambda _: DownloadResponse(contents=io.BytesIO(b"text"))))
    assert databricks_api.read_file("/a") == b"text"


def test_read_file_refuses_a_response_without_contents(monkeypatch):
    _answer(monkeypatch, files=SimpleNamespace(download=lambda _: DownloadResponse()))
    with pytest.raises(DatabricksApiError, match="the contents of /a"):
        databricks_api.read_file("/a")


def test_make_database_login_reads_the_host_and_the_token(monkeypatch):
    _answer_login(monkeypatch, ENDPOINT, "a-token")
    assert databricks_api.make_database_login("an-endpoint") == DatabaseLogin("a-host", "a-client", "a-token")


@pytest.mark.parametrize(
    ("endpoint", "token", "missing"),
    [
        (Endpoint(), "a-token", "the database's status"),
        (Endpoint(status=EndpointStatus()), "a-token", "the database's hosts"),
        (Endpoint(status=EndpointStatus(hosts=EndpointHosts())), "a-token", "the database's host"),
        (ENDPOINT, None, "the database's token"),
    ],
)
def test_make_database_login_names_what_the_response_lacks(monkeypatch, endpoint, token, missing):
    _answer_login(monkeypatch, endpoint, token)
    # the end too: "host" is the start of "hosts"
    with pytest.raises(DatabricksApiError, match=f"{missing}$"):
        databricks_api.make_database_login("an-endpoint")


def test_start_job_refuses_a_job_without_an_id(monkeypatch):
    _answer(monkeypatch, jobs=SimpleNamespace(list=lambda name: [BaseJob()]))
    with pytest.raises(DatabricksApiError, match="the id of the job"):
        databricks_api.start_job("a_job_without_an_id", {})
