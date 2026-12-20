"""The status bar of a page: a bar at the top, Back at its left and the page's title in its center when given, the
rest of its elements drawn by the page."""

from nicegui import ui

from _shared.settings import VERSION


class StatusBar(ui.grid):
    """Where its elements sit: the page draws more of them in left, center and right.

    - center: in the middle of the bar, whatever is at the sides
    - three columns: the outer two share what is left of the width
    - title: in center, bold, and subtitle under it in grey, such as the day
    - back_url: a Back button at the left, to that page
    """

    def __init__(self, title: str = "", *, subtitle: str = "", back_url: str | None = None) -> None:
        super().__init__(columns="1fr auto 1fr")
        self.classes("w-full items-center")
        with self:
            self.left = ui.row().classes("justify-self-start items-center")
            self.center = ui.row().classes("justify-self-center items-center")
            self.right = ui.row().classes("justify-self-end items-center")
        if back_url is not None:
            with self.left:
                draw_back_button(back_url)
        with self.center:
            if title:
                ui.label(title).classes("text-xl font-bold")
            if subtitle:
                ui.label(subtitle).classes("text-lg text-gray-500")


def draw_back_button(url: str) -> ui.button:
    """Back, to the page at url: in the status bar, or in a dialog that covers the page."""
    return ui.button("Back", icon="arrow_back", on_click=lambda: ui.navigate.to(url)).props("flat")


def draw_version_label() -> ui.label:
    """The version of the web apps (VERSION), small and grey: at the left of a start page's status bar."""
    return ui.label(VERSION).classes("text-sm text-gray-500")
