"""The connect dialog of the drip and drain page: over the page whenever no pen is connected."""

from collections.abc import Callable

from nicegui import ui

from _shared.ui.status_bar import draw_back_button
from journal_entries import page_urls
from journal_entries.core.pens.pen import Pen


class ConnectDialog(ui.dialog):
    """Connect pen, open while the pen is not connected, read from the pen itself: it keeps no copy.

    - persistent: Escape and a click outside do not close it, only a pen that connects
    - Back, to the app's start: another walk can be chosen without a pen
    - Connect pen, or a spinner while the pen is connecting: from the click, with Chrome's chooser open
    - attach_connect makes the button connect the pen (pen_link.py), as Chrome opens its chooser only from a click
    """

    def __init__(self, pen: Pen, attach_connect: Callable[[ui.button], None]) -> None:
        super().__init__()
        self.props("persistent")
        self.bind_value_from(pen, "connected", backward=lambda connected: not connected)
        with self, ui.card().classes("items-center"):
            ui.label("OnePen is disconnected").classes("text-lg font-bold")
            connect = ui.button("Connect pen", icon="bluetooth")
            connect.bind_visibility_from(pen, "connecting", backward=lambda connecting: not connecting)
            with ui.row().classes("items-center") as connecting:
                ui.spinner()
                ui.label("Connecting...")
            connecting.bind_visibility_from(pen, "connecting")
            draw_back_button(page_urls.HOME)
        attach_connect(connect)
