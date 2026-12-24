from enum import StrEnum

from pyspark.errors import PySparkException
from pyspark.sql import SparkSession

import ctl_loads
import ingest_file
import ingest_lakebase
from delivery import Delivery, RefusedAtIngest
from queries import SchemaPrefix, quote_all, read_columns, read_query

_INSERT_BRONZE = read_query("insert_bronze")


class Source(StrEnum):
    FILE = "file"
    LAKEBASE = "lakebase"


# also in bronze's DDL and dbt's load_metadata_columns var: change all three
LOAD_METADATA_COLUMNS = ("row_id", "load_id")

_ROWS_VIEW = "delivery_rows"


def ingest(
    spark: SparkSession,
    schema_prefix: SchemaPrefix,
    webapps_catalog: str,
    dataset: str,
    load_id: str,
    source: str,
    source_name: str,
    allow_overwrite: str,
) -> None:
    # source and allow_overwrite: any text, as a job parameter is
    delivery = None
    try:
        bronze, is_overwrite_allowed, known_source = check_parameters(
            spark, schema_prefix, dataset, source, allow_overwrite
        )
        delivery = _read_delivery(spark, schema_prefix, webapps_catalog, dataset, known_source, source_name)
        _check_delivery(spark, schema_prefix, dataset, bronze, delivery, is_overwrite_allowed)
        rows = _copy_to_bronze(spark, schema_prefix, dataset, load_id, delivery)
    except RefusedAtIngest as refusal:
        uri = delivery.uri if delivery else refusal.uri or source_name
        content_hash = delivery.content_hash if delivery else refusal.content_hash
        ctl_loads.insert_load(spark, schema_prefix, load_id, dataset, "refused_at_ingest", uri, content_hash)
        raise RefusedAtIngest(f"{dataset}: {uri} refused: {refusal}") from refusal

    # landed only after bronze: if this fails, the orphaned rows are never read and the delivery can be sent again
    ctl_loads.insert_load(spark, schema_prefix, load_id, dataset, "landed", delivery.uri, delivery.content_hash)
    print(f"{dataset}: {delivery.uri} landed as {load_id}, {rows} rows")


def check_parameters(
    spark: SparkSession, schema_prefix: SchemaPrefix, dataset: str, source: str, allow_overwrite: str
) -> tuple[list[str], bool, Source]:
    # the dataset first: a uri is made from its name
    bronze = _read_bronze_columns(spark, schema_prefix, dataset)
    if allow_overwrite.lower() not in ("true", "false"):
        raise RefusedAtIngest(f"allow_overwrite is {allow_overwrite!r}: give true or false")
    if source not in Source:
        raise RefusedAtIngest(f"unknown source {source!r}: give one of {', '.join(Source)}")
    return bronze, allow_overwrite.lower() == "true", Source(source)


def check_columns(bronze: list[str], dataset: str, columns: list[str]) -> None:
    problems = []
    if missing := sorted(set(bronze) - set(columns)):
        problems.append(f"missing {missing}")
    if extra := sorted(set(columns) - set(bronze)):
        problems.append(f"not in bronze {extra}")
    if twice := sorted({name for name in columns if columns.count(name) > 1}):
        problems.append(f"twice {twice}")
    if problems:
        raise RefusedAtIngest(f"the columns do not match brnz_{dataset}: " + "; ".join(problems))


def _read_bronze_columns(spark: SparkSession, schema_prefix: SchemaPrefix, dataset: str) -> list[str]:
    bronze_schema = f"{schema_prefix.schema_start}_bronze"
    columns = read_columns(spark, schema_prefix.catalog, bronze_schema, f"brnz_{dataset}") or []
    bronze = [name for name in columns if name not in LOAD_METADATA_COLUMNS]
    if not bronze:
        raise RefusedAtIngest(f"unknown dataset {dataset!r}: no bronze table brnz_{dataset}")
    return bronze


def _read_delivery(
    spark: SparkSession,
    schema_prefix: SchemaPrefix,
    webapps_catalog: str,
    dataset: str,
    source: Source,
    source_name: str,
) -> Delivery:
    match source:
        case Source.FILE:
            return ingest_file.read_delivery(spark, schema_prefix, dataset, source_name)
        case Source.LAKEBASE:
            return ingest_lakebase.read_delivery(spark, webapps_catalog, dataset, source_name)


def _check_delivery(
    spark: SparkSession,
    schema_prefix: SchemaPrefix,
    dataset: str,
    bronze: list[str],
    delivery: Delivery,
    is_overwrite_allowed: bool,
) -> None:
    if not is_overwrite_allowed:
        if loads := ctl_loads.read_loads_not_failed(spark, schema_prefix, delivery.content_hash):
            listed = ", ".join(f"{load['load_id']} ({load['state']})" for load in loads)
            raise RefusedAtIngest(f"the same content was loaded before: {listed}")
    check_columns(bronze, dataset, delivery.columns)


def _copy_to_bronze(
    spark: SparkSession, schema_prefix: SchemaPrefix, dataset: str, load_id: str, delivery: Delivery
) -> int:
    delivery.make_rows().createOrReplaceTempView(_ROWS_VIEW)
    parameters = {"schema_prefix": str(schema_prefix), "dataset": dataset, "load_id": load_id, "rows_view": _ROWS_VIEW}
    text = _INSERT_BRONZE.format(columns=quote_all(delivery.columns))
    try:
        (result,) = spark.sql(text, args=parameters).collect()
    except PySparkException as error:
        if delivery.explain_failure and (reason := delivery.explain_failure(error)):
            raise RefusedAtIngest(reason) from error
        raise
    return result["num_inserted_rows"]
