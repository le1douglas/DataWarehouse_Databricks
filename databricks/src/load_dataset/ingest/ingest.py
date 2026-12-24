# by hand from the dev container, on serverless compute (some 20 s to connect):
#   DATABRICKS_SERVERLESS_COMPUTE_ID=auto /opt/venvs/databricks/bin/python \
#       databricks/src/load_dataset/ingest/ingest.py --schema-prefix dev.dev --webapps-catalog webapps_dev \
#       --load-id <digits> --dataset plants_batches --source file --source-name <file> --allow-overwrite false
import argparse

from databricks.connect import DatabricksSession

from ingest_delivery import ingest
from queries import SchemaPrefix


def main() -> None:
    parser = argparse.ArgumentParser()
    # dev.dev or prod.prod
    parser.add_argument("--schema-prefix", required=True)
    parser.add_argument("--webapps-catalog", required=True)
    parser.add_argument("--load-id", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--source-name", required=True)
    parser.add_argument("--allow-overwrite", required=True)
    arguments = parser.parse_args()

    spark = DatabricksSession.builder.getOrCreate()
    ingest(
        spark,
        SchemaPrefix.parse(arguments.schema_prefix),
        arguments.webapps_catalog,
        arguments.dataset,
        arguments.load_id,
        arguments.source,
        arguments.source_name,
        arguments.allow_overwrite,
    )


if __name__ == "__main__":
    main()
