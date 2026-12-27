from collections.abc import Callable

from nicegui import ui

# forward comes in from the right, back from the left
SLIDES = {True: "slide-left", False: "slide-right"}


class RoomPanels(ui.tab_panels):
    """The slide is set by the move, not by the panels' order: Quasar slides by their order, and with two panels taken
    in turn that is forward and back alternately. The page must have a fixed height: more scrolls inside the panel."""

    def __init__(self, draw: Callable[[], None], index: int) -> None:
        self._shown = "a"
        super().__init__(value=self._shown, animated=True)
        self.classes("w-full grow")
        self._draw = draw
        self._index = index
        with self:
            # p-2, not Quasar's 16px: room for the ring and the shadow of a card, which the panels clip to slide
            self._panels = {name: ui.tab_panel(name).classes("p-2") for name in ("a", "b")}
        self._draw_in(self._shown)

    def show(self, index: int) -> None:
        if index == self._index:
            self._draw_in(self._shown)
            return
        slide = SLIDES[index > self._index]
        self.props(f"transition-prev={slide} transition-next={slide}")
        hidden = "b" if self._shown == "a" else "a"
        self._draw_in(hidden)
        self._index = index
        self._shown = hidden
        self.set_value(hidden)

    def _draw_in(self, name: str) -> None:
        panel = self._panels[name]
        panel.clear()
        with panel:
            self._draw()
