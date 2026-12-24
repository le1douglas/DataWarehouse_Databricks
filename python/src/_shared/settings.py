import os
from zoneinfo import ZoneInfo

# an empty or unknown TZ stops the app: the container's clock would fall back to UTC silently
TIMEZONE = ZoneInfo(os.environ["TZ"])
# None in the local container
DATABRICKS_APP_PORT = os.environ.get("DATABRICKS_APP_PORT")
VERSION = os.environ["RELEASE"]
CATALOG = os.environ["DBT_CATALOG"]
SQL_WAREHOUSE_ID = os.environ["DATABRICKS_SQL_WAREHOUSE_HTTP_PATH"].rsplit("/", 1)[-1]
DATABASE_ENDPOINT = f"projects/webapps-{CATALOG}/branches/main/endpoints/primary"
