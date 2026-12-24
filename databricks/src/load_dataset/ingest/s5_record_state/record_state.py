from typing import Literal

from pyspark.sql import SparkSession

from _shared.sql_text import read_query
from load_dataset.ingest._shared.load_request import LoadRequest

_INSERT_LOAD = read_query(__file__, "insert_load")

# the states ingest writes: the later ones are record_outcome.sql's
type LoadState = Literal["landed", "refused_at_ingest"]


def record_state(
    spark: SparkSession, request: LoadRequest, state: LoadState, uri: str, content_hash: str | None
) -> None:
    spark.sql(
        _INSERT_LOAD,
        args={
            "schema_prefix": str(request.schema_prefix),
            "load_id": request.load_id,
            "dataset": request.dataset,
            "state": state,
            "uri": uri,
            "content_hash": content_hash,
        },
    )
