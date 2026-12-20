"""A draft's submitted file in its dataset's landing volume, looked up, read and written through Databricks' Files API
(databricks_api.py).

- the file: <dataset>/<day>-<draft>.csv (get_submitted_file_name)
- the volume itself is asked, never the runs of the load: a run can fail before its file is there, and a file can be
  removed by hand
"""

import asyncio

from _shared.core.warehouse import databricks_api
from _shared.settings import get_landing_folder


async def is_there(dataset: str, landing_file_name: str) -> bool:
    """Whether the dataset's landing volume has the file: asked at Submit, before it overwrites the day's file.

    - DatabricksApiError: not known
    """
    return await asyncio.to_thread(databricks_api.is_file_there, _get_path(dataset, landing_file_name))


def read(dataset: str, landing_file_name: str) -> bytes | None:
    """The file's bytes, to make a missing draft again from (WorkInProgressCsv._create). None when there is no such
    file. A sync call, the event loop held meanwhile, under a second: the draft is read where it is missing.

    - DatabricksApiError: not known
    """
    return databricks_api.read_file(_get_path(dataset, landing_file_name))


async def write(dataset: str, landing_file_name: str, content: bytes) -> None:
    """The bytes written as the file, in place of one of that name: a draft submitted.

    - DatabricksApiError: not written, or not known to be
    """
    await asyncio.to_thread(databricks_api.write_file, _get_path(dataset, landing_file_name), content)


def _get_path(dataset: str, landing_file_name: str) -> str:
    return f"{get_landing_folder(dataset)}/{landing_file_name}"
