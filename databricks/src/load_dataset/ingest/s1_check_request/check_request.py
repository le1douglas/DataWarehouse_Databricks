from pyspark.sql import SparkSession

from load_dataset.ingest._shared.load_request import CheckedRequest, LoadRequest, Source
from load_dataset.ingest._shared.submission import RefusedAtIngest
from load_dataset.ingest._shared.table_columns import read_columns

# also in bronze's DDL and dbt's load_metadata_columns var: change all three
LOAD_METADATA_COLUMNS = ("row_id", "load_id")


def check_request(spark: SparkSession, request: LoadRequest) -> CheckedRequest:
    # the dataset first: a uri is made from its name
    return CheckedRequest(
        bronze_columns=_read_bronze_columns(spark, request),
        is_overwrite_allowed=_parse_allow_overwrite(request.allow_overwrite),
        source=_parse_source(request.source),
    )


def _read_bronze_columns(spark: SparkSession, request: LoadRequest) -> list[str]:
    bronze_schema = f"{request.schema_prefix.schema_start}_bronze"
    columns = read_columns(spark, request.schema_prefix.catalog, bronze_schema, f"brnz_{request.dataset}") or []
    bronze_columns = [name for name in columns if name not in LOAD_METADATA_COLUMNS]
    if not bronze_columns:
        raise RefusedAtIngest(f"unknown dataset {request.dataset!r}: no bronze table brnz_{request.dataset}")
    return bronze_columns


def _parse_allow_overwrite(text: str) -> bool:
    if text.lower() not in ("true", "false"):
        raise RefusedAtIngest(f"allow_overwrite is {text!r}: give true or false")
    return text.lower() == "true"


def _parse_source(text: str) -> Source:
    if text not in Source:
        raise RefusedAtIngest(f"unknown source {text!r}: give one of {', '.join(Source)}")
    return Source(text)
