# a webapp's draft and its submitted file: the draft in the work-in-progress volume, the file in the landing volume
# - imported as utils.drafts.drafts: the dags folder is on the python path
# - the draft: <WORK_IN_PROGRESS_MOUNT>/<dataset>/<draft>.csv, the webapps' volume, mounted into the scheduler
#   (docker/compose.yaml). one file per draft, read and written by one visitor at a time
# - each submission one file in the landing volume, <dataset>/<yyyy-mm-dd>-<draft>.csv, named by the webapp: no file is
#   held twice. a draft submitted is moved there (move), and copied back when the webapp finds it missing (restore)
# - airflow moves the files both ways, the webapps never reach databricks
import os
from pathlib import Path

from utils.ingestion import landing


def get_draft_path(dataset: str, draft: str) -> Path:
    # the draft's file, or ValueError for a name that is not a bare one
    # - the dataset is one of list_datasets: airflow checks the params when the run starts
    if not draft.strip() or "/" in draft or "\\" in draft or draft.startswith("."):
        raise ValueError(f"the draft name {draft!r} is not the name of a draft alone")
    # - WORK_IN_PROGRESS_MOUNT read here, not at import: only the scheduler has it, the dag-processor parses without it
    return Path(os.environ["WORK_IN_PROGRESS_MOUNT"]) / dataset / f"{draft}.csv"


def move(dataset: str, draft: str, landing_file_name: str) -> None:
    # the draft's bytes, unchanged, to the landing volume as landing_file_name, replacing a file of that name, then
    # the draft deleted: a page closed during the load leaves no draft behind
    # - deleted only once the file there has the draft's size: a copy that fails deletes nothing
    # - no draft: FileNotFoundError, nothing copied. the run fails before ingest
    # - an edit of the draft during the copy: the sizes differ, the run fails and the draft stays
    draft_path = get_draft_path(dataset, draft)
    path = landing.get_path(dataset, landing_file_name)
    content = draft_path.read_bytes()
    landing.upload(path, content)
    if (size := landing.get_size(path)) != len(content):
        raise RuntimeError(f"{path} holds {size} bytes after the upload of {draft_path}, {len(content)} bytes")
    draft_path.unlink()
    print(f"{draft_path} moved to {path}, {len(content)} bytes")


def restore(dataset: str, draft: str, landing_file_name: str) -> bool:
    # the file landing_file_name of the landing volume copied back as the draft, replacing it: True. no such file:
    # nothing copied, False, so the webapp makes the draft new
    # - written to a file beside it, then renamed over it: a page reading the draft never sees half of it
    draft_path = get_draft_path(dataset, draft)
    path = landing.get_path(dataset, landing_file_name)
    if landing.get_size(path) is None:
        print(f"no file at {path}: no draft restored")
        return False
    content = landing.download(path)
    draft_path.parent.mkdir(parents=True, exist_ok=True)
    partial = draft_path.with_name(f".{draft_path.name}.restoring")
    partial.write_bytes(content)
    partial.replace(draft_path)
    print(f"{path} restored as {draft_path}, {len(content)} bytes")
    return True
