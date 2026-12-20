"""What differs per site and setup, not with the code, and what is decided once for every web app, such as where a
submitted file goes and its name: changed here, without touching any logic. Each web app's own settings are in its
folder (python/src/<web app>/settings.py)."""

import os
from zoneinfo import ZoneInfo

# read here, not from the container's clock, which falls back to UTC silently: an empty or unknown TZ stops the app
TIMEZONE = ZoneInfo(os.environ["TZ"])
# the port databricks gives the server when it runs as an app there (databricks/resources/webapps.app.yml). None in the
# local container, which serves on NiceGUI's own and reloads the code at each save
DATABRICKS_APP_PORT = os.environ.get("DATABRICKS_APP_PORT")
# the version the home page shows: RELEASE, the git tag in prod, dev in dev
VERSION = os.environ["RELEASE"]
# the environment's catalog, dev or prod (DBT_CATALOG), which its schemas' names start with too
CATALOG = os.environ["DBT_CATALOG"]
# the SQL warehouse the web apps' queries run on: the end of its http path, /sql/1.0/warehouses/<id>
SQL_WAREHOUSE_ID = os.environ["DATABRICKS_SQL_WAREHOUSE_HTTP_PATH"].rsplit("/", 1)[-1]
# the web apps' own database, of their drafts and persistent settings: one lakebase project (databricks/databricks.yml),
# a branch per environment, each a database of its own. prod's is the project's first, whose name is production
DATABASE_ENDPOINT = f"projects/webapps/branches/{'production' if CATALOG == 'prod' else CATALOG}/endpoints/primary"


def get_landing_folder(dataset: str) -> str:
    """The dataset's landing volume, where a submitted file is put and its load reads it, such as
    /Volumes/dev/dev_landing/grosens_readings."""
    return f"/Volumes/{CATALOG}/{CATALOG}_landing/{dataset}"


def get_submitted_file_name(draft_name: str, day: str) -> str:
    """The name of a draft's submitted file of the day in the landing volume, <day>-<draft name>.csv, such as
    2026-12-15-morning.csv: the day first, so files sort by day, the dataset already the folder. The same rule for
    every dataset.

    - day: yyyy-mm-dd, or a placeholder to show the rule, such as <yyyy-mm-dd>
    - a Submit the same day overwrites the file of the same draft only
    """
    return f"{day}-{draft_name}.csv"
