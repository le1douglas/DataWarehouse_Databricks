"""Always in TIMEZONE: the container's own clock falls back to UTC silently."""

from datetime import date, datetime

from _shared.settings import TIMEZONE


def now() -> datetime:
    return datetime.now(TIMEZONE)


def today() -> date:
    return now().date()
