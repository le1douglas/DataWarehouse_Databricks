"""The clock of the web apps: the one place it is read, always in TIMEZONE, never the container's own, which falls
back to UTC silently."""

from datetime import date, datetime

from _shared.settings import TIMEZONE


def now() -> datetime:
    """This moment, in TIMEZONE, with its offset."""
    return datetime.now(TIMEZONE)


def today() -> date:
    """Today's date in TIMEZONE."""
    return now().date()
