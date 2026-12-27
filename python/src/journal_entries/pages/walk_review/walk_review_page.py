from nicegui import ui

from _shared.core import clock
from _shared.ui.submit.submit_page import draw_submit_page
from journal_entries import page_urls
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft
from journal_entries.core.walk.walk import get_walk_title, is_review_allowed
from journal_entries.settings import ALWAYS_ALLOW_REVIEW, WALKS


@ui.page(page_urls.WALK_REVIEW)
async def draw_walk_review_page(name: str) -> None:
    if name not in WALKS:
        ui.navigate.to(page_urls.HOME)
        return
    # kept after a Submit, new once its last Submit was before today, so not reviewed
    draft = JournalEntryDraft(name)
    draft.open(clock.today())
    if not is_review_allowed(draft, ALWAYS_ALLOW_REVIEW.get()):
        ui.navigate.to(page_urls.get_walk_url(name))
        return
    draw_submit_page(
        draft,
        title=f"{get_walk_title(name)}: review",
        back_url=page_urls.get_walk_url(name),
        on_user_done=lambda: ui.navigate.to(page_urls.HOME),
    )
