"""The status of a failure of a draft's check, the one vocabulary of the web apps for it: what a failure shows, in its
color, wherever it shows (_shared/ui/draft_grid/failure_status_classes.py). dbt's own word for it is a test's
severity, error or warn: draft_check.py turns one into the other."""

from enum import StrEnum


class FailureStatus(StrEnum):
    """fail: a test that refuses a load, so the draft is not sent. warn: a test that only warns."""

    FAIL = "fail"
    WARN = "warn"
