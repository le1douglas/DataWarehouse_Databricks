"""What a load of a walk ended with, from its report (load_dataset.read_report), or why there is none: what a page shows
once its run has ended."""

import logging
from dataclasses import dataclass, field
from typing import Self

from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.core.warehouse.failures_feedback_load import FailuresFeedbackLoad, read_failures_feedback_load
from _shared.core.warehouse.failures_feedback_row import FailuresFeedbackRow, read_failures_feedback_rows

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LoadOutcome:
    """A load's end, in words, and its failures.

    - headline: the load's state in words, or why there is no report
    - is_reported: false when there is no report, such as Databricks not reached: headline says why, no failures
    - is_published: the load reached silver and gold
    - replaced_rows: the load's rows that replace a row of silver with the same key
    - failures_load: the failures of the walk as a whole
    - failures_rows: the failures of its rows
    """

    headline: str
    is_reported: bool = True
    is_published: bool = False
    replaced_rows: int = 0
    failures_load: list[FailuresFeedbackLoad] = field(default_factory=list)
    failures_rows: list[FailuresFeedbackRow] = field(default_factory=list)

    @classmethod
    def from_report(cls, report: dict) -> Self:
        """The outcome of a load from its report. A missing key raises: a report not shaped as the spec."""
        return cls(
            # null when dbt broke before any test
            headline=report["state_description"] or f"The load ended {report['state']}: its run in Databricks says why",
            is_published=load_dataset.is_published(report),
            replaced_rows=report["replaced_rows"],
            failures_load=read_failures_feedback_load(report),
            failures_rows=read_failures_feedback_rows(report),
        )

    @classmethod
    def unreported(cls, headline: str) -> Self:
        """A load with no report to show: the headline says why, such as Databricks not reached."""
        return cls(headline=headline, is_reported=False)


async def read_run_outcome(run: JobRun) -> LoadOutcome:
    """The outcome of a run that has ended, from its report. No report, or the report not read: an outcome not
    reported, its headline why, and a warning logged."""
    try:
        report = await load_dataset.read_report(run)
    except DatabricksApiError as error:
        logger.warning("run %s: its report not read: %r", run.run_id, error)
        return LoadOutcome.unreported(f"The load's report not read: {error}")
    if report is None:
        logger.warning("run %s: the load ended with no report", run.run_id)
        return LoadOutcome.unreported("The load ended with no report: its run in Databricks says why")
    return LoadOutcome.from_report(report)
