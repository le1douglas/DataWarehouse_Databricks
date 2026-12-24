from collections.abc import Callable
from pathlib import Path

from nicegui import ui
from nicegui.events import GenericEventArguments

from journal_entries.core.journal_entry.journal_entry import Metric
from journal_entries.core.pens.mock_pen import SEND_INTERVAL, MockPen
from journal_entries.core.pens.one_pen import OnePen
from journal_entries.core.pens.pen import Pen

ONE_PEN_JS = (Path(__file__).parent / "one_pen.js").read_text()

type AttachConnect = Callable[[ui.button], object]


def link_pen(
    use_mock_pen: bool, on_live: Callable[[Metric, float | None], None], on_error: Callable[[str], None]
) -> tuple[Pen, AttachConnect]:
    if use_mock_pen:
        mock_pen = MockPen(on_live=on_live, on_error=on_error)
        return mock_pen, link_mock_pen(mock_pen)
    one_pen = OnePen(on_live=on_live, on_error=on_error)
    return one_pen, link_one_pen(one_pen)


def link_one_pen(pen: OnePen) -> AttachConnect:
    """Chrome opens the chooser only from a click: connectOnePen runs in the browser."""
    ui.add_body_html(f"<script>{ONE_PEN_JS}</script>")
    ui.on("one_pen_connecting", lambda event: pen.receive_connecting(event.args["connecting"]))
    ui.on("one_pen_connected", lambda event: pen.receive_connected(event.args["name"]))
    ui.on("one_pen_disconnected", pen.receive_disconnected)
    ui.on("one_pen_error", lambda event: pen.receive_error(event.args["message"]))
    ui.on("one_pen_notify", lambda event: _pass_notification(pen, event))
    return lambda button: button.on("click", js_handler="() => connectOnePen()")


def link_mock_pen(pen: MockPen) -> AttachConnect:
    ui.timer(SEND_INTERVAL, pen.send_live_values)
    return lambda button: button.on_click(pen.connect)


def _pass_notification(pen: OnePen, event: GenericEventArguments) -> None:
    """Sent by the browser as hex."""
    pen.receive_notification(event.args["uuid"], bytes.fromhex(event.args["hex"]))
