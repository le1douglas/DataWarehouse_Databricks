"""Airflow's REST API, the web apps' only way to the warehouse: a DAG's runs started, looked at and read, one class
for every DAG a web app uses (load_dataset.py, rooms.py).

- async: a page calls it in the event loop. a sync caller that must wait for a run, such as the rooms or a draft made
  again, calls run_to_end_blocking, which runs it with asyncio.run in a thread of its own
- what a run's end means is the caller's: a failed run is a state like any other, never raised here
- a read (GET) tried again after a failure that may pass (is_transient), a start (POST) never: a second try could
  start a second run
- no login: Airflow makes whoever reaches it admin (x-airflow-env in compose.yaml)
"""

import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

import httpx

from _shared.settings import AIRFLOW_API_URL

# the states a run ends in
FINISHED_STATES = ("success", "failed")
SUCCESS_STATE = "success"
# seconds each call waits for Airflow's answer
CALL_TIMEOUT = 30.0
# seconds between two looks at a run, and between two tries of a read
POLL_INTERVAL = 2.0
# the tries of a read, the first included
READ_TRIES = 3

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DagRun:
    """A run of a DAG as Airflow last said: its id, and its state, such as queued, running, success or failed."""

    run_id: str
    state: str

    def has_ended(self) -> bool:
        """Whether it has ended, success or failed."""
        return self.state in FINISHED_STATES


class AirflowDag:
    """One DAG of Airflow, by its id, such as load_dataset.

    - every call opens its own client: a few calls a minute, nothing to keep open between them
    - httpx.HTTPError from every call: Airflow could not be reached or refused it
    """

    def __init__(self, dag_id: str) -> None:
        self.dag_id = dag_id

    async def start_run(self, conf: dict[str, Any]) -> str:
        """Starts a run with the conf, its params, and returns its id. logical_date null: a run started by hand, like
        the Trigger button's. Tried once."""
        async with _make_client() as client:
            response = await client.post(f"/dags/{self.dag_id}/dagRuns", json={"logical_date": None, "conf": conf})
        response.raise_for_status()
        return response.json()["dag_run_id"]

    async def get_run(self, run_id: str) -> DagRun:
        """The run as it stands."""
        body = await self._get(f"/dags/{self.dag_id}/dagRuns/{run_id}")
        return DagRun(run_id=run_id, state=body["state"])

    async def find_latest_run(self, conf_contains: str) -> DagRun | None:
        """The latest run whose conf contains the text, whatever its state, queued included. None when there is
        none."""
        body = await self._get(
            f"/dags/{self.dag_id}/dagRuns",
            params={"conf_contains": conf_contains, "order_by": "-run_after", "limit": 1},
        )
        runs = body["dag_runs"]
        if not runs:
            return None
        return DagRun(run_id=runs[0]["dag_run_id"], state=runs[0]["state"])

    async def get_task_states(self, run_id: str) -> dict[str, str | None]:
        """The state of each task of the run, by its task id: None for a task not scheduled yet.

        - one page: the web apps' DAGs have fewer tasks than the API's default limit
        """
        body = await self._get(f"/dags/{self.dag_id}/dagRuns/{run_id}/taskInstances")
        return {task["task_id"]: task["state"] for task in body["task_instances"]}

    async def read_xcom(self, run_id: str, task_id: str) -> Any | None:
        """The XCom return_value of the task of the run. None when it has none (404)."""
        path = f"/dags/{self.dag_id}/dagRuns/{run_id}/taskInstances/{task_id}/xcomEntries/return_value"
        body = await self._get(path, missing_ok=True)
        return None if body is None else body["value"]

    async def run_to_end(self, conf: dict[str, Any], task_id: str, timeout: float) -> Any:
        """Starts a run with the conf, waits for its end, and returns the XCom of the task: a DAG that only reads, such
        as get_reference_data.

        - RuntimeError: the run failed, its log in Airflow says why
        - TimeoutError: the run had not ended after timeout seconds
        """
        run_id = await self.start_run(conf)
        run = await self.wait_for_end(run_id, timeout)
        if run.state != SUCCESS_STATE:
            raise RuntimeError(f"the run {run_id} of {self.dag_id} failed: its log in Airflow says why")
        return await self.read_xcom(run_id, task_id)

    def run_to_end_blocking(self, conf: dict[str, Any], task_id: str, timeout: float) -> Any:
        """run_to_end, for a sync caller in the event loop: the run waited for in a thread, with its own loop, the
        event loop held meanwhile, a few seconds. One visitor at a time, so accepted where the page cannot go on
        without the answer, such as its rows.

        - RuntimeError, TimeoutError, httpx.HTTPError: as run_to_end
        """
        with ThreadPoolExecutor(max_workers=1) as thread:
            return thread.submit(asyncio.run, self.run_to_end(conf, task_id, timeout)).result()

    async def wait_for_end(self, run_id: str, timeout: float) -> DagRun:
        """The run once it has ended, looked at every POLL_INTERVAL. TimeoutError: not ended after timeout seconds."""
        deadline = time.monotonic() + timeout
        while not (run := await self.get_run(run_id)).has_ended():
            if time.monotonic() + POLL_INTERVAL > deadline:
                raise TimeoutError(f"the run {run_id} of {self.dag_id} had not ended after {timeout:.0f} seconds")
            await asyncio.sleep(POLL_INTERVAL)
        return run

    async def _get(self, path: str, params: dict | None = None, *, missing_ok: bool = False) -> Any | None:
        """The JSON body of a GET, tried READ_TRIES times while its failure may pass. missing_ok: None for a 404."""
        async with _make_client() as client:
            for try_number in range(1, READ_TRIES + 1):
                try:
                    response = await client.get(path, params=params)
                    if missing_ok and response.status_code == httpx.codes.NOT_FOUND:
                        return None
                    response.raise_for_status()
                    return response.json()
                except httpx.HTTPError as error:
                    if try_number == READ_TRIES or not is_transient(error):
                        raise
                    logger.warning("%s: not read, read again: %r", path, error)
                await asyncio.sleep(POLL_INTERVAL)
        raise AssertionError("unreachable: the last try returns or raises")


def is_transient(error: httpx.HTTPError) -> bool:
    """Whether the failure may pass by asking again: Airflow not reached or too slow (a transport error), or a 5xx.
    A 4xx would come back the same."""
    if isinstance(error, httpx.TransportError):
        return True
    return isinstance(error, httpx.HTTPStatusError) and error.response.is_server_error


def _make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=AIRFLOW_API_URL, timeout=CALL_TIMEOUT)
