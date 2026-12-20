"""The OnePen: its state, and what its bytes mean. The browser holds the connection, over Web Bluetooth
(pages/walk/ui/one_pen.js), and the page passes on what happens to it (pages/walk/ui/pen_link.py).

The few lines that decode a live value: the protocol was first worked out in the datastreamer (bluelab_datastreamer/
onepen.py, deleted 2026-11-27, in git at 842c7a5).
"""

from collections.abc import Callable

from journal_entries.core.pens.pen import Pen

# the characteristics of the live values, 01 to 03 of the pen service
LIVE_CHARACTERISTICS = {f"983dd3da-d46f-bc05-0100-{number:02d}c278b6b50a" for number in (1, 2, 3)}
# byte 0 of a live value is a tag that says which metric it is
LIVE_TAGS = {ord("P"): "ph", ord("E"): "ec", ord("T"): "temperature"}
# the mantissa of a value the pen has not got, such as ec with the probe dry
NO_READING = -9999


class OnePen(Pen):
    """The pen the page talks to (Pen): what the browser says of the connection comes in by the receive methods.

    What happens goes to the callbacks:
    - on_live: a metric (ph, ec, temperature) and its value, None for one the pen has not got
    - on_error: a message, such as a pen that could not be connected

    connected turns false by Disconnect, or with the pen gone, such as out of range.
    """

    def __init__(
        self,
        on_live: Callable[[str, float | None], None],
        on_error: Callable[[str], None],
    ) -> None:
        self.on_live = on_live
        self.on_error = on_error
        self.connected = False
        # true from the click on Connect until the pen is connected, or the chooser closed without one
        self.connecting = False
        # the name of the pen connected last, such as ONE-A1F0, empty before the first
        self.name = ""

    def receive_connecting(self, connecting: bool) -> None:
        self.connecting = connecting

    def receive_connected(self, name: str) -> None:
        self.name = name
        self.connected = True

    def receive_disconnected(self) -> None:
        self.connected = False

    def receive_error(self, message: str) -> None:
        """The browser has let the connection go, quietly, such as for a pen that went while it was being
        connected: so it is gone here too."""
        self.receive_disconnected()
        self.on_error(message)

    def receive_notification(self, uuid: str, data: bytes) -> None:
        """The bytes a characteristic sent. The tag, not the characteristic, says which metric it is. other
        characteristics are ignored."""
        if uuid in LIVE_CHARACTERISTICS and data and data[0] in LIVE_TAGS:
            self.on_live(LIVE_TAGS[data[0]], decode_value(data[1:4]))


def decode_value(group: bytes) -> float | None:
    """A value of three bytes: the mantissa as int16 little endian, then the exponent as int8, which divides,
    or multiplies when negative. None for a value the pen has not got."""
    mantissa = int.from_bytes(group[:2], "little", signed=True)
    if mantissa == NO_READING:
        return None
    exponent = int.from_bytes(group[2:3], "little", signed=True)
    return mantissa / 10**exponent if exponent >= 0 else mantissa * 10**-exponent
