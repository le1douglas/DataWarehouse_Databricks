"""The growing rooms, from the warehouse's ref_rooms (seed_rooms.csv), read through Airflow's DAG get_reference_data:
the rooms a draft is made with, in the order they are walked. A web app finds its rooms by what they are, their
assigned_stage and room_time, never by a list of its own.

- read once per process, at the first call that needs them, such as a draft made new: that call waits for the run, a
  few seconds, and holds the event loop meanwhile. one visitor at a time, so accepted over a read at the server's start
- Airflow not reached, or the run failed: the call raises and nothing is kept, so the next call tries again
- a seed changed: read at the server's next start, after setup_warehouse rebuilt ref_rooms
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import cache

from _shared.core.warehouse.airflow_api import AirflowDag

DAG = AirflowDag("get_reference_data")
# the reference model the rooms are read from, and the task whose XCom is its rows
REFERENCE = "ref_rooms"
ROWS_TASK_ID = "get_rows"
# the most a first call waits for the run's end, the DAG's retries included
READ_TIMEOUT = 120.0

# a row of ref_rooms, each column → its value as text. the columns read here are never null: ref_rooms' tests
type RoomRow = dict[str, str]


def get_room_names(assigned_stage: str, room_time: str | None = None) -> list[str]:
    """The names of the rooms of the stage, and of the room_time when given, such as 1.30, in the order they are
    walked: ref_rooms' record_index.

    - RuntimeError, TimeoutError, httpx.HTTPError: the rooms could not be read (AirflowDag.run_to_end)
    """
    rows = [
        row
        for row in _read_rows()
        if row["assigned_stage"] == assigned_stage and (room_time is None or row["room_time"] == room_time)
    ]
    return [row["room"] for row in sorted(rows, key=lambda row: int(row["record_index"]))]


@cache
def _read_rows() -> list[RoomRow]:
    """Every row of ref_rooms, read from Airflow at the first call of the process, kept after. A sync call from the
    event loop: the async read runs with its own loop in a thread, waited for."""
    read = DAG.run_to_end({"reference": REFERENCE}, ROWS_TASK_ID, READ_TIMEOUT)
    with ThreadPoolExecutor(max_workers=1) as thread:
        return thread.submit(asyncio.run, read).result()
