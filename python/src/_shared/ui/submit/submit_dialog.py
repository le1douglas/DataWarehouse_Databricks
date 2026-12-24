import asyncio
from collections.abc import Callable

from nicegui import ui


class SubmitDialog(ui.dialog):
    """Persistent: Escape and a click outside do not close it, so nothing is edited or submitted while it is open."""

    def __init__(self, on_done: Callable[[], None]) -> None:
        super().__init__()
        self.props("persistent")
        # a future of its own each time it is asked
        self._answer: asyncio.Future[bool] | None = None
        with self, ui.card():
            self._message = ui.label().classes("text-lg")
            with ui.row().classes("items-center no-wrap") as self._checking_box:
                ui.spinner(size="1.5em")
                self._checking = ui.label()
            with ui.column().classes("w-full") as self._question_box:
                self._question = ui.label()
                self._note = ui.label().classes("text-caption text-grey-7")
                with ui.row().classes("w-full justify-end"):
                    ui.button("Cancel", on_click=lambda: self._give_answer(False)).props("flat")
                    self._no_button = ui.button(on_click=lambda: self._give_answer(False)).props("outline")
                    self._yes_button = ui.button(color="negative", on_click=lambda: self._give_answer(True))
            with ui.row().classes("w-full justify-end") as self._submitted_box:
                ui.button("Done", icon="done", on_click=on_done).props("autofocus")

    def show_checking(self, submitted: str, activity: str) -> None:
        self._message.set_text(f"Submitting {submitted}")
        self._checking.set_text(activity)
        self._checking_box.set_visibility(True)
        self._question_box.set_visibility(False)
        self._submitted_box.set_visibility(False)
        self.open()

    async def ask(self, question: str, note: str, no: str, yes: str) -> bool:
        """True for yes, False for no and Cancel. The dialog stays open either way: the page closes it."""
        self._checking_box.set_visibility(False)
        self._question.set_text(question)
        self._note.set_text(note)
        self._no_button.set_text(no)
        self._yes_button.set_text(yes)
        self._question_box.set_visibility(True)
        self._answer = asyncio.get_running_loop().create_future()
        try:
            return await self._answer
        finally:
            self._answer = None
            self._question_box.set_visibility(False)
            self._checking_box.set_visibility(True)

    def show_submitted(self, submitted: str) -> None:
        self._message.set_text(f"Submitted {submitted}")
        self._checking_box.set_visibility(False)
        self._submitted_box.set_visibility(True)

    def _give_answer(self, answer: bool) -> None:
        """A second click before ask returns changes nothing."""
        if self._answer is not None and not self._answer.done():
            self._answer.set_result(answer)
