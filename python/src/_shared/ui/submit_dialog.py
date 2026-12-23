"""The submit dialog of a page that submits a draft: over the page from the click on Submit, while the draft is checked,
the question whether to overwrite, then, once its load has started, the user's part done."""

import asyncio
from collections.abc import Callable

from nicegui import ui


class SubmitDialog(ui.dialog):
    """The draft being submitted, open from the click on Submit, opened by the page.

    - persistent: Escape and a click outside do not close it, so nothing is edited or submitted while it is open
    - one for the page, opened again each time, with what is submitted in words, such as morning
    - first a spinner with what it waits for (show_checking), then the question with Cancel and its two answers (ask).
      Submit stopped, by Cancel, a failed check or an error: closed by the page
    - the load started: Submitted and Done (on_done): the page's, through the SubmitFlow (submit_flow.py). the load
      itself is not shown
    """

    def __init__(self, on_done: Callable[[], None]) -> None:
        super().__init__()
        self.props("persistent")
        # the answer to the question asked, None for Cancel: a future of its own each time it is asked
        self._answer: asyncio.Future[bool | None] | None = None
        with self, ui.card():
            self._message = ui.label().classes("text-lg")
            with ui.row().classes("items-center no-wrap") as self._checking_box:
                ui.spinner(size="1.5em")
                self._checking = ui.label()
            with ui.column().classes("w-full") as self._question_box:
                self._question = ui.label()
                self._note = ui.label().classes("text-caption text-grey-7")
                with ui.row().classes("w-full justify-end"):
                    ui.button("Cancel", on_click=lambda: self._give_answer(None)).props("flat")
                    self._no_button = ui.button(on_click=lambda: self._give_answer(False)).props("outline")
                    self._yes_button = ui.button(color="negative", on_click=lambda: self._give_answer(True))
            with ui.row().classes("w-full justify-end") as self._submitted_box:
                ui.button("Done", icon="done", on_click=on_done).props("autofocus")

    def show_checking(self, submitted: str, activity: str) -> None:
        """Opens, or stays open, with what is submitted and a spinner beside activity, what Submit waits for, such as
        the draft's check."""
        self._message.set_text(f"Submitting {submitted}")
        self._checking.set_text(activity)
        self._checking_box.set_visibility(True)
        self._question_box.set_visibility(False)
        self._submitted_box.set_visibility(False)
        self.open()

    async def ask(self, question: str, note: str, no: str, yes: str) -> bool | None:
        """The question in place of the spinner, its note under it, with Cancel and its two answers: no outlined, yes
        in red. True for yes, False for no, None for Cancel. Either way the dialog stays open, the spinner back: the
        page closes it or shows it submitted."""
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
        """The user's part done, its load started: Submitted and Done."""
        self._message.set_text(f"Submitted {submitted}")
        self._checking_box.set_visibility(False)
        self._submitted_box.set_visibility(True)

    def _give_answer(self, answer: bool | None) -> None:
        """Cancel or an answer clicked: ask returns it. A second click before it does changes nothing."""
        if self._answer is not None and not self._answer.done():
            self._answer.set_result(answer)
