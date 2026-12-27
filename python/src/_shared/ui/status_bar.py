from nicegui import ui

from _shared.settings import VERSION


class StatusBar(ui.grid):
    """Back at the left when back_url is given, the title in the center. The page draws more in left, center, right."""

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
    return ui.button("Back", icon="arrow_back", on_click=lambda: ui.navigate.to(url)).props("flat")


def draw_version_label() -> ui.label:
    return ui.label(VERSION).classes("text-sm text-gray-500")
