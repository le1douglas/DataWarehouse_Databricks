from collections.abc import Callable

from nicegui import ui

from _shared.core.draft import Draft
from _shared.core.draft_row import DraftRow
from _shared.ui.draft_grid.draft_grid import CellInput, DraftGrid, keep_as_typed
from _shared.ui.page_layout import fill_screen_height
from _shared.ui.status_bar import StatusBar
from _shared.ui.submit.submit_flow import SubmitFlow, do_nothing


def draw_submit_page[Row: DraftRow](
    draft: Draft[Row],
    *,
    title: str,
    back_url: str,
    subtitle: str = "",
    read_cell_input: CellInput = keep_as_typed,
    on_user_done: Callable[[], None] = do_nothing,
) -> None:
    ui.page_title(title)
    fill_screen_height()
    status_bar = StatusBar(title, subtitle=subtitle, back_url=back_url)
    with status_bar.right:
        ui.button("Submit", icon="send", on_click=lambda: submit_flow.submit()).props("flat")
    # drawn where the flow is made: its report box above the grid
    submit_flow = SubmitFlow(
        draft,
        on_user_done=on_user_done,
        on_failures=lambda failures: grid.show_failures(failures),
    )
    grid = DraftGrid(draft, read_cell_input).classes("w-full grow")
