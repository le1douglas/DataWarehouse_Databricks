from unittest.mock import MagicMock

import pytest
from databricks.sdk.service.postgres import Endpoint, EndpointHosts, EndpointStatus

from _shared.lakebase_connection import connect


@pytest.mark.parametrize("status", [None, EndpointStatus(), EndpointStatus(hosts=EndpointHosts())])
def test_a_database_without_a_host_is_refused_before_it_connects(monkeypatch, status):
    client = MagicMock()
    client.postgres.get_endpoint.return_value = Endpoint(status=status)
    connect_to_postgres = MagicMock()
    monkeypatch.setattr("psycopg.connect", connect_to_postgres)
    with pytest.raises(RuntimeError, match="no host for projects/webapps-dev/branches/main/endpoints/primary"):
        connect(client, "projects/webapps-dev/branches/main")
    connect_to_postgres.assert_not_called()
