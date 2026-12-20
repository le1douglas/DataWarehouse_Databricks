# a load's first row in ctl_loads, landed or refused_at_ingest, and the loads a file had before
# - append only: one row per state, the load's current state is its latest row (ctl_loads__current)
# - the states after landed are written by the job's sql tasks
from pyspark.sql import Row, SparkSession

from queries import read_query

_INSERT_LOAD = read_query("insert_load")
_LOADS_NOT_FAILED = read_query("loads_not_failed")


def insert_load(
    spark: SparkSession,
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
    spark.sql(
        _INSERT_LOAD,
        args={
            "schema_prefix": schema_prefix,
            "load_id": load_id,
            "dataset": dataset,
            "state": state,
            "uri": uri,
            "content_hash": content_hash,
            "state_description": state_description,
        },
    )


def read_loads_not_failed(spark: SparkSession, schema_prefix: str, content_hash: str) -> list[Row]:
    # the loads of a file, by its content_hash, that reached bronze and did not fail: each its load_id and current state
    return spark.sql(_LOADS_NOT_FAILED, args={"schema_prefix": schema_prefix, "content_hash": content_hash}).collect()
