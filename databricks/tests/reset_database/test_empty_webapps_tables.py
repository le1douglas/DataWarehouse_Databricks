from unittest.mock import MagicMock

import pytest
from databricks.sdk.service.postgres import Endpoint, EndpointHosts, EndpointStatus

from empty_webapps_tables import connect, empty_tables


def _make_connection(tables: list[str]) -> MagicMock:
    # a connection whose first query, the schema's tables, returns these
    connection = MagicMock()
    connection.execute.return_value.fetchall.return_value = [tuple(table.split(".")) for table in tables]
    return connection


def test_every_table_found_is_truncated_in_one_statement_and_the_settings_are_left_out_of_the_search():
    connection = _make_connection(["journal_entries.morning", "grosens_readings.grosens"])

    assert empty_tables(connection) == ["journal_entries.morning", "grosens_readings.grosens"]

    search, truncate = connection.execute.call_args_list
    assert search.args[1] == (["webapps.settings"],)
    assert truncate.args[0].as_string(None) == 'truncate "journal_entries"."morning", "grosens_readings"."grosens"'


def test_without_a_table_nothing_is_truncated():
    connection = _make_connection([])
    assert empty_tables(connection) == []
    assert connection.execute.call_count == 1


@pytest.mark.parametrize("database_branch", ["projects/webapps-prod/branches/main", "", "dev"])
def test_any_other_branch_is_refused_before_a_call(database_branch):
    client = MagicMock()
    with pytest.raises(ValueError, match="only dev is reset"):
        connect(client, database_branch)
    assert client.mock_calls == []


@pytest.mark.parametrize("status", [None, EndpointStatus(), EndpointStatus(hosts=EndpointHosts())])
def test_a_database_without_a_host_is_refused_before_it_connects(monkeypatch, status):
    client = MagicMock()
    client.postgres.get_endpoint.return_value = Endpoint(status=status)
    connect_to_postgres = MagicMock()
    monkeypatch.setattr("psycopg.connect", connect_to_postgres)
    with pytest.raises(RuntimeError, match="no host for projects/webapps-dev/branches/main/endpoints/primary"):
        connect(client, "projects/webapps-dev/branches/main")
    connect_to_postgres.assert_not_called()
