"""dbt's word for it is a test's severity, error or warn: draft_check.py turns one into the other."""

from enum import StrEnum


class FailureStatus(StrEnum):
    FAIL = "fail"
    WARN = "warn"
