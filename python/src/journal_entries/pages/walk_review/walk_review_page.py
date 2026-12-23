"""The review page of a walk, /journal_entries/<walk>/review: its draft as a grid, its submission, and the load of
the submission. The page is the shared submit page (_shared/ui/submit_page.py): only what is the walk's own is here."""

from nicegui import ui

from _shared.core import clock
from _shared.core.warehouse.submission import open_draft
from _shared.ui.submit_page import draw_submit_page
from journal_entries import page_urls
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft
from journal_entries.core.walk.walk import get_walk_title, is_review_allowed
from journal_entries.settings import ALWAYS_ALLOW_REVIEW, WALKS


@ui.page(page_urls.WALK_REVIEW)
async def draw_walk_review_page(name: str) -> None:
    """The draft of the walk of the name as a grid, each value edited in place. Back to the walk page, where the pen is
    connected again. Done of a published load goes back to the app's start, the walk done. Another name goes back to
    the app's start, a walk not complete to its page (but with always allow review set, settings dialog)."""
    if name not in WALKS:
        ui.navigate.to(page_urls.HOME)
        return
    # kept after a Submit, new once its run has ended and started before today, so not reviewed
    today = clock.today()
    draft = JournalEntryDraft(name)
    await open_draft(draft, today)
    # reviewed only when submitted: a walk not complete goes back to its page, but with always allow review set
    review_allowed = is_review_allowed(draft, ALWAYS_ALLOW_REVIEW.get())
    if not review_allowed:
        ui.navigate.to(page_urls.get_walk_url(name))
        return
    draw_submit_page(
        draft,
        title=f"{get_walk_title(name)}: review",
        back_url=page_urls.get_walk_url(name),
        is_submit_allowed=review_allowed,
        on_user_done=lambda: ui.navigate.to(page_urls.HOME),
    )
