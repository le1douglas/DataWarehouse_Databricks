# the landing volumes: where a file to load is put, one volume per dataset, in the environment's catalog
# - imported as utils.ingestion.landing: the dags folder is on the python path
# - /Volumes/<catalog>/dw_landing/<dataset>/<file_name>, declared by the bundle (databricks_bundle/databricks.yml)
# - a file is put there by a person, or by load_dataset's move_draft for a webapp's Submit, which overwrites the file of
#   the same name: a draft submitted again the same day. the pipeline never moves or deletes one, loaded or refused
# - its files through the files api (databricks-sdk), signed in as the service principal from DATABRICKS_HOST,
#   DATABRICKS_CLIENT_ID and DATABRICKS_CLIENT_SECRET (docker/compose.yaml): no sql warehouse is woken
import io
import os
import re
from functools import cache

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound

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


def get_size(path: str) -> int | None:
    # the file's size in bytes, None when no file is there: the files api's 404
    # - any other error raises: the workspace not reached, no privilege
    try:
        return _client().files.get_metadata(path).content_length
    except NotFound:
        return None


def upload(path: str, content: bytes) -> None:
    # writes the bytes to path, replacing a file there
    _client().files.upload(path, io.BytesIO(content), overwrite=True)


def download(path: str) -> bytes:
    # the file's bytes. NotFound when no file is there
    return _client().files.download(path).contents.read()


@cache
def _client() -> WorkspaceClient:
    # one per task process: it signs in once, and renews its token itself
    return WorkspaceClient()
