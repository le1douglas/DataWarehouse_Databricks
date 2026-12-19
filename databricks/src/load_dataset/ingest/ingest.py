# the ingest task of the job load_dataset (databricks/resources/load_dataset.job.yml): the script it runs
# - only the way in: the arguments read, the load_id made and handed to the later tasks. the work is ingest_file's
# - the modules next to it are imported by name: a script's own folder is on python's path
# - its sql runs on the job's own serverless compute, through spark, not on the sql warehouse
# - by hand from the dev container, the same code on databricks' serverless compute, which takes some 20 s to connect:
#   DATABRICKS_SERVERLESS_COMPUTE_ID=auto /opt/venvs/databricks/bin/python \
#       databricks/src/load_dataset/ingest/ingest.py --schema-prefix dev.dev --dataset plants_batches \
#       --landing-file-name <file>
import argparse

from databricks.connect import DatabricksSession
from databricks.sdk.runtime import dbutils

from ingest_file import ingest
from load_id import make_load_id


def main() -> None:
    parser = argparse.ArgumentParser()
    # the catalog and the start of its schemas' names, dev.dev or prod.prod, as in the ddl
    parser.add_argument("--schema-prefix", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--landing-file-name", required=True)
    arguments = parser.parse_args()

    # handed over before anything can fail: the report of a file ingest refuses needs it too
    # - outside a job it goes nowhere
    load_id = make_load_id()
    dbutils.jobs.taskValues.set(key="load_id", value=load_id)
    print(f"load_id {load_id}")

    # in a job, the session it already has
    spark = DatabricksSession.builder.getOrCreate()
    ingest(spark, arguments.schema_prefix, arguments.dataset, load_id, arguments.landing_file_name)


if __name__ == "__main__":
    main()
