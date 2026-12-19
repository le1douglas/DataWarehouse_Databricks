# a load's first row in ctl_loads, landed or refused_at_ingest, and the loads a file had before
# - append only: one row per state, the load's current state is its latest row (ctl_loads__current)
# - the states after landed are written by the job's sql tasks
from databricks.sql.client import Connection

from warehouse import query, read_query

_INSERT_LOAD = read_query("insert_load")
_LOADS_NOT_FAILED = read_query("loads_not_failed")


def insert_load(
    connection: Connection,
    schema_prefix: str,
    load_id: str,
    dataset: str,
    state: str,
    uri: str,
    content_hash: str | None,
    state_description: str,
) -> None:
    # - content_hash: none when there was no file to hash
    # - state_description: the rows landed, or why ingest refused the file
    query(
        connection,
        _INSERT_LOAD,
        {
            "schema_prefix": schema_prefix,
            "load_id": load_id,
            "dataset": dataset,
            "state": state,
            "uri": uri,
            "content_hash": content_hash,
            "state_description": state_description,
        },
    )


def read_loads_not_failed(connection: Connection, schema_prefix: str, content_hash: str) -> list[dict[str, str]]:
    # the loads of a file, by its content_hash, that reached bronze and did not fail: each its load_id and current state
    return query(connection, _LOADS_NOT_FAILED, {"schema_prefix": schema_prefix, "content_hash": content_hash})
