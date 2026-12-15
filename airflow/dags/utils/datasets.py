# the datasets, one per staging model of the dbt project, stg_<dataset>.sql: the dropdown of a dag's dataset param
# - imported as utils.datasets: the dags folder is on the python path
# - read each time a dag is parsed: a folder listing, no database, so a new staging model is a dataset at the next parse
# - a staging model without its bronze table, brnz_<dataset>, is a dataset with no columns: ingest refuses its file
import os
from pathlib import Path

# the dbt project the dbt tasks run in (DBT_PROJECT_DIR: docker/Dockerfile)
_STAGING_FOLDER = Path(os.environ["DBT_PROJECT_DIR"]) / "models" / "staging"


def list_datasets() -> list[str]:
    # sorted, so the dropdown keeps one order
    return sorted(path.stem.removeprefix("stg_") for path in _STAGING_FOLDER.glob("stg_*.sql"))
