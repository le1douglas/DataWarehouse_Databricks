"""What a load of a walk ended with, read from the warehouse's views of control by its load_id, the run's id, or why
it could not be read: what a page shows once its run has ended.

- ctl_loads__current for its state in words, then, for a load not published, the views of what failed in it:
  ctl_failures__load and ctl_failures__rows (data_build_tool/models/control/), queries on the SQL warehouse
  (databricks_api.py), in a thread each, as the client blocks
- a published load shows no failures: only its state is read
"""

import asyncio
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from _shared.core.warehouse import databricks_api
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.core.warehouse.failures_feedback_load import FailuresFeedbackLoad, read_failures_feedback_load
from _shared.core.warehouse.failures_feedback_row import FailuresFeedbackRow, read_failures_feedback_rows

logger = logging.getLogger(__name__)

# the state of a load that reached silver and gold (control.ctl_loads)
PUBLISHED_STATE = "published"
# the schema of the views: control's
_LAYER = "control"


def _read_query(name: str) -> str:
    """A query from sql/<name>.sql next to this module."""
    return (Path(__file__).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")


_LOAD_STATE_QUERY = _read_query("load_state")
_FAILURES_LOAD_QUERY = _read_query("failures_load")
_FAILURES_ROWS_QUERY = _read_query("failures_rows")


@dataclass(frozen=True)
class LoadOutcome:
    """A load's end, in words, and its failures.

    - headline: the load's state in words, such as how many rows it replaced, or why it could not be read
    - is_reported: false when it could not be read, such as Databricks not reached: headline says why, no failures
    - is_published: the load reached silver and gold
    - failures_load: the failures of the walk as a whole
    - failures_rows: the failures of its rows
    """

    headline: str
    is_reported: bool = True
    is_published: bool = False
    failures_load: list[FailuresFeedbackLoad] = field(default_factory=list)
    failures_rows: list[FailuresFeedbackRow] = field(default_factory=list)

    @classmethod
    def unreported(cls, headline: str) -> Self:
        """A load whose outcome could not be read: the headline says why, such as Databricks not reached."""
        return cls(headline=headline, is_reported=False)


async def read_run_outcome(run: JobRun) -> LoadOutcome:
    """The outcome of a run that has ended, from the views. Not read, or the load not in them: an outcome not reported,
    its headline why, and a warning logged."""
    try:
        return await _read_outcome(str(run.run_id))
    except DatabricksApiError as error:
        logger.warning("run %s: its outcome not read: %r", run.run_id, error)
        return LoadOutcome.unreported(f"The load's outcome not read: {error}")
    except (KeyError, TypeError, ValueError) as error:
        # a failure's row without a column its field names, a json that does not parse, or a row with no record_index,
        # as a file's: the views changed, or the load is not a walk's
        logger.warning("run %s: its failures not shaped as expected: %r", run.run_id, error)
        return LoadOutcome.unreported(f"The load's failures could not be read: {error!r}")


async def _read_outcome(load_id: str) -> LoadOutcome:
    """The load's state, then its failures when it was not published."""
    parameters = {"load_id": load_id}
    loads = await asyncio.to_thread(databricks_api.query, _LOAD_STATE_QUERY, _LAYER, parameters)
    if not loads:
        logger.warning("load %s: not in ctl_loads", load_id)
        return LoadOutcome.unreported("The load was not recorded: its run in Databricks says why")
    (load,) = loads
    # null when dbt broke before any test
    headline = load["state_description"] or f"The load ended {load['state']}: its run in Databricks says why"
    if load["state"] == PUBLISHED_STATE:
        return LoadOutcome(headline=headline, is_published=True)
    failures_load, failures_rows = await asyncio.gather(
        asyncio.to_thread(databricks_api.query, _FAILURES_LOAD_QUERY, _LAYER, parameters),
        asyncio.to_thread(databricks_api.query, _FAILURES_ROWS_QUERY, _LAYER, parameters),
    )
    return LoadOutcome(
        headline=headline,
        failures_load=read_failures_feedback_load(failures_load),
        failures_rows=read_failures_feedback_rows(failures_rows),
    )
