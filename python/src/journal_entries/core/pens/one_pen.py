"""The protocol was first worked out in the datastreamer (bluelab_datastreamer/onepen.py, deleted 2026-11-27, in
git at 842c7a5)."""

from collections.abc import Callable

from journal_entries.core.journal_entry.journal_entry import Metric
from journal_entries.core.pens.pen import Pen

LIVE_CHARACTERISTICS = {f"983dd3da-d46f-bc05-0100-{number:02d}c278b6b50a" for number in (1, 2, 3)}
# byte 0 of a live value is a tag that says which metric it is
LIVE_TAGS: dict[int, Metric] = {ord("P"): "ph", ord("E"): "ec", ord("T"): "temperature"}
# a value the pen has not got, such as ec with the probe dry
NO_READING = -9999


class OnePen(Pen):
    def __init__(
        self,
        on_live: Callable[[Metric, float | None], None],
        on_error: Callable[[str], None],
    ) -> None:
        self.on_live = on_live
        self.on_error = on_error
        self.connected = False
        self.connecting = False
        self.name = ""

    def receive_connecting(self, connecting: bool) -> None:
        self.connecting = connecting

    def receive_connected(self, name: str) -> None:
        self.name = name
        self.connected = True

    def receive_disconnected(self) -> None:
        self.connected = False

    def receive_error(self, message: str) -> None:
        """The browser has let the connection go quietly, such as for a pen that went while it was being connected."""
        self.receive_disconnected()
        self.on_error(message)

    def receive_notification(self, uuid: str, data: bytes) -> None:
        """The tag, not the characteristic, says which metric it is."""
        if uuid in LIVE_CHARACTERISTICS and data and data[0] in LIVE_TAGS:
            self.on_live(LIVE_TAGS[data[0]], decode_value(data[1:4]))


def decode_value(group: bytes) -> float | None:
    """The mantissa as int16 little endian, then the exponent as int8, which divides, or multiplies when negative."""
    mantissa = int.from_bytes(group[:2], "little", signed=True)
    if mantissa == NO_READING:
        return None
    exponent = int.from_bytes(group[2:3], "little", signed=True)
    return mantissa / 10**exponent if exponent >= 0 else mantissa * 10**-exponent
