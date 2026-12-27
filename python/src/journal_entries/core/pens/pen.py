from typing import Protocol


class Pen(Protocol):
    """Its state is its own: the page reads it, and keeps no copy."""

    connected: bool
    connecting: bool
    name: str
