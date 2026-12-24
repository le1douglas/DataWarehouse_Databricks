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
) -> None:
    spark.sql(
        _INSERT_LOAD,
        args={
            "schema_prefix": schema_prefix,
            "load_id": load_id,
            "dataset": dataset,
            "state": state,
            "uri": uri,
            "content_hash": content_hash,
        },
    )


def read_loads_not_failed(spark: SparkSession, schema_prefix: str, content_hash: str) -> list[Row]:
    return spark.sql(_LOADS_NOT_FAILED, args={"schema_prefix": schema_prefix, "content_hash": content_hash}).collect()
