"""What differs per site and setup, not with the code, and what is decided once for every web app, such as where a
submitted file goes and its name: changed here, without touching any logic. Each web app's own settings are in its
folder (python/src/<web app>/settings.py)."""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

# read here, not from the container's clock, which falls back to UTC silently: an empty or unknown TZ stops the app
TIMEZONE = ZoneInfo(os.environ["TZ"])
# the version the home page shows: RELEASE in the env file, the git tag in prod, dev in dev
VERSION = os.environ["RELEASE"]
# the user files (USER_FILES_DIR in the env file), at the same path as in airflow: a load's file_path is relative to it
USER_FILES_MOUNT = Path(os.environ["USER_FILES_MOUNT"])
# the drafts, each web app's work-in-progress csvs: a volume of their own, dev and prod each theirs
WORK_IN_PROGRESS_MOUNT = Path(os.environ["WORK_IN_PROGRESS_MOUNT"])
# Airflow's REST API, which a web app starts a load through (core/warehouse/airflow_api.py)
AIRFLOW_API_URL = os.environ["AIRFLOW_API_URL"]


def get_submitted_files_folder(dataset: str) -> Path:
    """The dataset's folder of the user files, which its loads read: USER_FILES_MOUNT/<dataset>. Made when a file is
    copied there."""
    return USER_FILES_MOUNT / dataset


def get_submitted_file_name(draft_name: str, day: str) -> str:
    """The name of a draft's submitted file of the day, <day>-<draft name>.csv, such as 2026-12-15-morning.csv: the
    day first, so files sort by day, the dataset already the folder. The same rule for every dataset.

    - day: yyyy-mm-dd, or a placeholder to show the rule, such as <yyyy-mm-dd>
    - a Submit the same day overwrites the file of the same draft only
    """
    return f"{day}-{draft_name}.csv"
