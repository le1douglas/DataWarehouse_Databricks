from typing import Literal

from pyspark.sql import Row, SparkSession

from queries import SchemaPrefix, read_query

_INSERT_LOAD = read_query("insert_load")
_LOADS_NOT_FAILED = read_query("loads_not_failed")

# the states ingest writes: the later ones are record_outcome.sql's
type LoadState = Literal["landed", "refused_at_ingest"]


def insert_load(
    spark: SparkSession,
    schema_prefix: SchemaPrefix,
    load_id: str,
    dataset: str,
    state: LoadState,
    uri: str,
    content_hash: str | None,
) -> None:
    spark.sql(
        _INSERT_LOAD,
        args={
            "schema_prefix": str(schema_prefix),
            "load_id": load_id,
            "dataset": dataset,
            "state": state,
            "uri": uri,
            "content_hash": content_hash,
        },
    )


def read_loads_not_failed(spark: SparkSession, schema_prefix: SchemaPrefix, content_hash: str) -> list[Row]:
    parameters = {"schema_prefix": str(schema_prefix), "content_hash": content_hash}
    return spark.sql(_LOADS_NOT_FAILED, args=parameters).collect()
