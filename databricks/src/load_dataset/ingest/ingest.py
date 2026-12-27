# one task for databricks, five steps in here, each a folder next to this file, s1_ to s5_
# by hand from the dev container, on serverless compute (some 20 s to connect):
#   DATABRICKS_SERVERLESS_COMPUTE_ID=auto /opt/venvs/databricks/bin/python \
#       databricks/src/run_task.py load_dataset.ingest.ingest --schema-prefix dev.dev --webapps-catalog webapps_dev \
#       --load-id <digits> --dataset plants_batches --source file --source-name <file> --allow-overwrite false
import argparse

from databricks.connect import DatabricksSession
from pyspark.sql import SparkSession

from _shared.schema_prefix import SchemaPrefix
from load_dataset.ingest._shared.delivery import RefusedAtIngest
from load_dataset.ingest._shared.load_request import LoadRequest
from load_dataset.ingest.s1_check_request.check_request import check_request
from load_dataset.ingest.s2_read_delivery.read_delivery import read_delivery
from load_dataset.ingest.s3_check_delivery.check_delivery import check_delivery
from load_dataset.ingest.s4_copy_to_bronze.copy_to_bronze import copy_to_bronze
from load_dataset.ingest.s5_record_state.record_state import record_state


def main() -> None:
    parser = argparse.ArgumentParser()
    # dev.dev or prod.prod
    parser.add_argument("--schema-prefix", type=SchemaPrefix.parse, required=True)
    parser.add_argument("--webapps-catalog", required=True)
    parser.add_argument("--load-id", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--source-name", required=True)
    parser.add_argument("--allow-overwrite", required=True)
    request = LoadRequest(**vars(parser.parse_args()))

    ingest(DatabricksSession.builder.getOrCreate(), request)


def ingest(spark: SparkSession, request: LoadRequest) -> None:
    delivery = None
    try:
        checked = check_request(spark, request)
        delivery = read_delivery(spark, request, checked.source)
        check_delivery(spark, request, checked, delivery)
        rows = copy_to_bronze(spark, request, delivery)
    except RefusedAtIngest as refusal:
        uri = delivery.uri if delivery else refusal.uri or request.source_name
        content_hash = delivery.content_hash if delivery else refusal.content_hash
        record_state(spark, request, "refused_at_ingest", uri, content_hash)
        raise RefusedAtIngest(f"{request.dataset}: {uri} refused: {refusal}") from refusal

    # landed only after bronze: if this fails, the orphaned rows are never read and the submission can be sent again
    record_state(spark, request, "landed", delivery.uri, delivery.content_hash)
    print(f"{request.dataset}: {delivery.uri} landed as {request.load_id}, {rows} rows")
