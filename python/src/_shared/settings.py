"""What differs per site and setup, not with the code, and what is decided once for every web app: changed here,
without touching any logic. Each web app's own settings are in its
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
# the web apps' own database, of their drafts, one table per draft, and persistent settings: a lakebase project per
# environment (databricks/resources/webapps.database.yml). its only branch is main
DATABASE_ENDPOINT = f"projects/webapps-{CATALOG}/branches/main/endpoints/primary"
