"""The journal entries web app, the drip and drain walks, as the server finds it (_shared/main.py). Every route under
/journal_entries, its folder's name (page_urls.py): the walk chosen at /journal_entries (pages/home/home_page.py), then
its page, /journal_entries/<walk> (pages/walk/walk_page.py), and its review, /journal_entries/<walk>/review
(pages/walk_review/walk_review_page.py).

- the pages: imported for their @ui.page (noqa: F401)
"""

from _shared.core.web_apps import WebApp
from journal_entries import page_urls
from journal_entries.pages.home import home_page  # noqa: F401
from journal_entries.pages.walk import walk_page  # noqa: F401
from journal_entries.pages.walk_review import walk_review_page  # noqa: F401
from journal_entries.settings import TITLE

WEB_APP = WebApp(title=TITLE, home_url=page_urls.HOME)
