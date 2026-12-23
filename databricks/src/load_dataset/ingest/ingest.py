# the ingest task of the job load_dataset (databricks/resources/load_dataset.job.yml): the script it runs
# - only the way in, the arguments read: the work is ingest_delivery's
# - the modules next to it are imported by name: a script's own folder is on python's path
# - its sql runs on the job's own serverless compute, through spark, not on the sql warehouse
# - by hand from the dev container, the same code on databricks' serverless compute, which takes some 20 s to connect:
#   DATABRICKS_SERVERLESS_COMPUTE_ID=auto /opt/venvs/databricks/bin/python \
#       databricks/src/load_dataset/ingest/ingest.py --schema-prefix dev.dev --webapps-catalog webapps_dev \
#       --load-id <digits> --dataset plants_batches --source file --source-name <file> --allow-overwrite false
import argparse

from databricks.connect import DatabricksSession

from ingest_delivery import ingest


def main() -> None:
    parser = argparse.ArgumentParser()
    # the catalog and the start of its schemas' names, dev.dev or prod.prod, as in the ddl
    parser.add_argument("--schema-prefix", required=True)
    # the web apps' database as a unity catalog catalog, webapps_dev or webapps_prod
    parser.add_argument("--webapps-catalog", required=True)
    # the job's run id, {{job.run_id}}: a load is one run of the job, and every task gets the same id
    parser.add_argument("--load-id", required=True)
    parser.add_argument("--dataset", required=True)
    # file or lakebase, and the name of what to read there: a file's, a table's. any other source is refused
    parser.add_argument("--source", required=True)
    parser.add_argument("--source-name", required=True)
    # true or false, as text: any other is refused
    parser.add_argument("--allow-overwrite", required=True)
    arguments = parser.parse_args()

    # in a job, the session it already has
    spark = DatabricksSession.builder.getOrCreate()
    ingest(
        spark,
        arguments.schema_prefix,
        arguments.webapps_catalog,
        arguments.dataset,
        arguments.load_id,
        arguments.source,
        arguments.source_name,
        arguments.allow_overwrite,
    )


if __name__ == "__main__":
    main()
