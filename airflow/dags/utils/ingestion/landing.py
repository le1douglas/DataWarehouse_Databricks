# the landing volumes: where a person puts a file to load, one volume per dataset, in the environment's catalog
# - imported as utils.ingestion.landing: the dags folder is on the python path
# - /Volumes/<catalog>/dw_landing/<dataset>/<file_name>, declared by the bundle (databricks_bundle/databricks.yml)
# - a file stays where it was put, loaded or refused
import os
import re

from utils.ingestion.refused_at_ingest import RefusedAtIngest

# what a file name may not hold, each a reason of its own
# - a / or a \: it would reach another folder, or another dataset's volume
# - * ? [ ] { }: read_files takes its path as a glob pattern, so the name would match other files
_FORBIDDEN = re.compile(r"[/\\*?\[\]{}]")


def get_path(dataset: str, file_name: str) -> str:
    # the file's path in the dataset's volume, or RefusedAtIngest for a name that is not a bare file name
    # - the dataset is one of list_datasets: airflow checks the params when the run starts
    # - a name that starts with _ or .: spark skips such a file as hidden, and would read it as empty
    if not file_name.strip():
        raise RefusedAtIngest("the file name is empty")
    if found := sorted(set(_FORBIDDEN.findall(file_name))):
        raise RefusedAtIngest(f"the file name {file_name!r} holds {' '.join(found)}: give the name of a file alone")
    if file_name.startswith(("_", ".")):
        raise RefusedAtIngest(f"the file name {file_name!r} starts with {file_name[0]}: such a file reads as empty")
    return f"/Volumes/{os.environ['DBT_CATALOG']}/dw_landing/{dataset}/{file_name}"
