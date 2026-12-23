"""The submit page of a draft, the same for every web app: its grid, each value edited in place, Submit, and the load
of the submission. A web app's page calls draw_submit_page with what differs: its title, where Back goes, what a cell
takes, when Submit is allowed, and what follows Done.

How the parts work together:
- StatusBar: Back, the title, Submit
- SubmitFlow (submit_flow.py): what Submit starts, the draft's check, the load dialog, the report box above the grid,
  and the latest load read as the page opens
- WorkInProgressGrid (work_in_progress_grid.py): the draft, and the failures of each check (show_failures)
"""

from collections.abc import Callable

from nicegui import ui

from _shared.core.draft import Draft
from _shared.ui.page_layout import fill_screen_height
from _shared.ui.status_bar import StatusBar
from _shared.ui.submit_flow import SubmitFlow, do_nothing
from _shared.ui.work_in_progress_grid import CellInput, WorkInProgressGrid, keep_as_typed


def draw_submit_page(
    draft: Draft,
    *,
    title: str,
    back_url: str,
    subtitle: str = "",
    read_cell_input: CellInput = keep_as_typed,
    is_submit_allowed: bool = True,
    on_user_done: Callable[[], None] = do_nothing,
) -> None:
    """The draft as a grid under the status bar, Submit at its right. A check that fails: why above the grid and on
    its cells, nothing sent. Published, the load dialog says so and Done calls on_user_done.

    - title: the browser tab's and the status bar's, subtitle under it, such as the day
    - back_url: where Back goes
    - read_cell_input: what a cell takes (CellInput), as typed by default
    - is_submit_allowed: Submit enabled, asked once as the page is drawn: the grid adds, deletes and moves no row.
      Enabled only once the page has read its latest load, so a Submit never races the outcome of the one before
    - on_user_done: SubmitFlow's, nothing by default
    """
    ui.page_title(title)
    fill_screen_height()
    status_bar = StatusBar(title, subtitle=subtitle, back_url=back_url)
    with status_bar.right:
        submit_button = ui.button("Submit", icon="send", on_click=lambda: submit_flow.submit()).props("flat")
        # disabled until the page has read its latest load (SubmitFlow), then as is_submit_allowed says
        submit_button.set_enabled(False)
    # its report box here, above the grid
    # - its latest load read once the page is connected, so after the grid is drawn
    submit_flow = SubmitFlow(
        draft,
        on_user_done=on_user_done,
        on_failures=lambda failures: grid.show_failures(failures),
        on_latest_run_read=lambda: submit_button.set_enabled(is_submit_allowed),
    )
    grid = WorkInProgressGrid(draft, read_cell_input).classes("w-full grow")
