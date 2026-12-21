# the landing volumes: where a file to load is put, one volume per dataset, in the environment's catalog
# - /Volumes/<catalog>/<catalog>_landing/<dataset>/<file_name>, declared by the bundle (databricks/databricks.yml)
# - a file is put there by a person, such as the plants batches': a web app's Submit sends its walk from the web apps'
#   database instead (ingest_lakebase). a load never moves or deletes one, loaded or refused: only dev's reset_database
#   does
import re

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound

from refused_at_ingest import RefusedAtIngest

# what a file name may not hold, each a reason of its own
# - a / or a \: it would reach another folder, or another dataset's volume
# - * ? [ ] { }: read_files takes its path as a glob pattern, so the name would match other files
_FORBIDDEN = re.compile(r"[/\\*?\[\]{}]")


def get_path(schema_prefix: str, dataset: str, file_name: str) -> str:
    # the file's path in the dataset's volume, or RefusedAtIngest for a name that is not a bare file name
    # - the dataset is a known one: ingest checks it first
    # - a name that starts with _ or .: spark skips such a file as hidden, and would read it as empty
    if not file_name.strip():
        raise RefusedAtIngest("the file name is empty")
    if found := sorted(set(_FORBIDDEN.findall(file_name))):
        raise RefusedAtIngest(f"the file name {file_name!r} holds {' '.join(found)}: give the name of a file alone")
    if file_name.startswith(("_", ".")):
        raise RefusedAtIngest(f"the file name {file_name!r} starts with {file_name[0]}: such a file reads as empty")
    catalog, schema_start = schema_prefix.split(".")
    return f"/Volumes/{catalog}/{schema_start}_landing/{dataset}/{file_name}"


def is_there(path: str) -> bool:
    # whether a file is at path, asked of the files api: no file is its 404, not an error's wording
    # - any other error raises: the workspace not reached, no privilege
    try:
        WorkspaceClient().files.get_metadata(path)
    except NotFound:
        return False
    return True
