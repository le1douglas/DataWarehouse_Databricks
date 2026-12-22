# the ingest task of the job load_dataset (databricks/resources/load_dataset.job.yml): the script it runs
# - only the way in: the arguments read, the source picked. the work is ingest_delivery's, with the source's module:
#   ingest_file or ingest_lakebase
# - the modules next to it are imported by name: a script's own folder is on python's path
# - its sql runs on the job's own serverless compute, through spark, not on the sql warehouse
# - by hand from the dev container, the same code on databricks' serverless compute, which takes some 20 s to connect:
#   DATABRICKS_SERVERLESS_COMPUTE_ID=auto /opt/venvs/databricks/bin/python \
#       databricks/src/load_dataset/ingest/ingest.py --schema-prefix dev.dev --webapps-catalog webapps_dev \
#       --load-id <digits> --dataset plants_batches --source file --source-name <file> --allow-overwrite false
import argparse

from databricks.connect import DatabricksSession

import ingest_file
import ingest_lakebase
from ingest_delivery import Source, ingest
from refused_at_ingest import RefusedAtIngest

# the job parameter source: which module finds and reads the delivery
SOURCES = ("file", "lakebase")


def pick_source(source: str, schema_prefix: str, webapps_catalog: str, dataset: str, source_name: str) -> Source:
    # - file: source_name is a file's bare name in the dataset's landing volume
    # - lakebase: source_name is a walk's name, its table in the web apps' catalog
    # - any other: refused as the delivery is located, recorded like any refusal
    if source == "file":
        return Source(lambda: ingest_file.locate(schema_prefix, dataset, source_name), ingest_file.read)
    if source == "lakebase":
        return Source(lambda: ingest_lakebase.locate(webapps_catalog, dataset, source_name), ingest_lakebase.read)

    def refuse() -> str:
        raise RefusedAtIngest(f"unknown source {source!r}: give one of {', '.join(SOURCES)}")

    return Source(refuse, ingest_file.read)


def main() -> None:
    parser = argparse.ArgumentParser()
    # the catalog and the start of its schemas' names, dev.dev or prod.prod, as in the ddl
    parser.add_argument("--schema-prefix", required=True)
    # the web apps' database as a unity catalog catalog, webapps_dev or webapps_prod
    parser.add_argument("--webapps-catalog", required=True)
    # the job's run id, {{job.run_id}}: a load is one run of the job, and every task gets the same id
    parser.add_argument("--load-id", required=True)
    parser.add_argument("--dataset", required=True)
    # file or lakebase (SOURCES), and the name of what to read there: a file's, a walk's
    parser.add_argument("--source", required=True)
    parser.add_argument("--source-name", required=True)
    # true or false, as text: any other is refused, recorded in ctl_loads (ingest_delivery)
    parser.add_argument("--allow-overwrite", required=True)
    arguments = parser.parse_args()

    # in a job, the session it already has
    spark = DatabricksSession.builder.getOrCreate()
    source = pick_source(
        arguments.source, arguments.schema_prefix, arguments.webapps_catalog, arguments.dataset, arguments.source_name
    )
    ingest(
        spark,
        arguments.schema_prefix,
        arguments.dataset,
        arguments.load_id,
        arguments.allow_overwrite,
        source,
        arguments.source_name,
    )


if __name__ == "__main__":
    main()
