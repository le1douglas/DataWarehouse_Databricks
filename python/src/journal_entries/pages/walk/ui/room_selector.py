from collections.abc import Callable
from typing import Any

from nicegui import ui


class RoomSelector(ui.row):
    def __init__(self, room: str, has_room: Callable[[int], bool], on_move: Callable[[int], Any]) -> None:
        super().__init__()
        self.room = room
        self.classes("items-center no-wrap")
        with self:
            # each chevron next to the room: Quasar's icon-right is the icon after the text, icon the one before
            previous = ui.button("Prev", on_click=lambda: on_move(-1)).props("flat icon-right=chevron_left")
            # asked again whenever the room changes
            previous.bind_enabled_from(self, "room", backward=lambda _: has_room(-1))
            label = ui.label().classes("text-xl font-bold")
            label.bind_text_from(self, "room")
            next_ = ui.button("Next", icon="chevron_right", on_click=lambda: on_move(1)).props("flat")
            next_.bind_enabled_from(self, "room", backward=lambda _: has_room(1))

    def set_room(self, room: str) -> None:
        self.room = room
