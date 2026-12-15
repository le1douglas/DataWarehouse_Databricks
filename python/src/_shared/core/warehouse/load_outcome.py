"""What a load of a file ended with, from its report (load_dataset.read_report), or why there is none: what a page shows
once its run has ended."""

import logging
from dataclasses import dataclass, field
from typing import Self

import httpx

from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.failures_feedback_load import FailuresFeedbackLoad, read_failures_feedback_load
from _shared.core.warehouse.failures_feedback_row import FailuresFeedbackRow, read_failures_feedback_rows

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LoadOutcome:
    """A load's end, in words, and its failures.

    - headline: the load's state in words, or why there is no report
    - is_reported: false when there is no report, such as Airflow not reached: headline says why, no failures
    - is_published: the load reached silver and gold
    - replaced_rows: the load's rows that replace a row of silver with the same key
    - failures_load: the failures of the file as a whole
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
            headline=report["state_description"] or f"The load ended {report['state']}: Airflow's log says why",
            is_published=load_dataset.is_published(report),
            # 0 when missing: the report of a load that ran while Airflow had no replaced_rows yet
            replaced_rows=report.get("replaced_rows", 0),
            failures_load=read_failures_feedback_load(report),
            failures_rows=read_failures_feedback_rows(report),
        )

    @classmethod
    def unreported(cls, headline: str) -> Self:
        """A load with no report to show: the headline says why, such as Airflow not reached."""
        return cls(headline=headline, is_reported=False)


async def read_run_outcome(run_id: str) -> LoadOutcome:
    """The outcome of a run that has ended, from its report. No report, or the report not read: an outcome not
    reported, its headline why, and a warning logged."""
    try:
        report = await load_dataset.read_report(run_id)
    except httpx.HTTPError as error:
        logger.warning("run %s: its report not read: %r", run_id, error)
        return LoadOutcome.unreported(f"The load's report not read: {error}")
    if report is None:
        logger.warning("run %s: the load ended with no report", run_id)
        return LoadOutcome.unreported("The load ended with no report: Airflow's log of report_failures says why")
    return LoadOutcome.from_report(report)
