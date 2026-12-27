from collections.abc import Callable

from nicegui import ui

from _shared.ui.status_bar import draw_back_button
from journal_entries import page_urls
from journal_entries.core.pens.pen import Pen


class ConnectDialog(ui.dialog):
    """Persistent: only a pen that connects closes it. Chrome opens its chooser only from a click: attach_connect."""

    def __init__(self, pen: Pen, attach_connect: Callable[[ui.button], object]) -> None:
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
