"""The pen in the walk page: what the browser says of a OnePen passed on to it, a MockPen's timer, and the button
that connects either. The pens themselves are in core/pens.

- link_pen: the pen of the setting made and linked, the one call of the page
- each link_ function made inside the page: its script, its events and its timer are of that page
- each returns what makes a button connect its pen: ConnectDialog's attach_connect
"""

from collections.abc import Callable
from pathlib import Path

from nicegui import ui
from nicegui.events import GenericEventArguments

from journal_entries.core.pens.mock_pen import SEND_INTERVAL, MockPen
from journal_entries.core.pens.one_pen import OnePen
from journal_entries.core.pens.pen import Pen

# the browser's side of the OnePen: the chooser, the connection and the notifications
ONE_PEN_JS = (Path(__file__).parent / "one_pen.js").read_text()

# what makes a button connect a pen
type AttachConnect = Callable[[ui.button], None]


def link_pen(
    use_mock_pen: bool, on_live: Callable[[str, float | None], None], on_error: Callable[[str], None]
) -> tuple[Pen, AttachConnect]:
    """The MockPen or the OnePen (settings.USE_MOCK_PEN), its live values to on_live, its errors to on_error, linked
    to the page, and what makes a button connect it."""
    if use_mock_pen:
        mock_pen = MockPen(on_live=on_live, on_error=on_error)
        return mock_pen, link_mock_pen(mock_pen)
    one_pen = OnePen(on_live=on_live, on_error=on_error)
    return one_pen, link_one_pen(one_pen)


def link_one_pen(pen: OnePen) -> AttachConnect:
    """The browser's events of the OnePen passed on to it. A button connects it through Chrome's chooser: in the
    browser, as Chrome opens the chooser only from a click."""
    ui.add_body_html(f"<script>{ONE_PEN_JS}</script>")
    ui.on("one_pen_connecting", lambda event: pen.receive_connecting(event.args["connecting"]))
    ui.on("one_pen_connected", lambda event: pen.receive_connected(event.args["name"]))
    ui.on("one_pen_disconnected", pen.receive_disconnected)
    ui.on("one_pen_error", lambda event: pen.receive_error(event.args["message"]))
    ui.on("one_pen_notify", lambda event: _pass_notification(pen, event))
    return lambda button: button.on("click", js_handler="() => connectOnePen()")


def link_mock_pen(pen: MockPen) -> AttachConnect:
    """The MockPen's live values sent every SEND_INTERVAL. A button connects it."""
    ui.timer(SEND_INTERVAL, pen.send_live_values)
    return lambda button: button.on_click(pen.connect)


def _pass_notification(pen: OnePen, event: GenericEventArguments) -> None:
    """The bytes of a notification, sent by the browser as hex."""
    pen.receive_notification(event.args["uuid"], bytes.fromhex(event.args["hex"]))
