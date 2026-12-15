"""Every url of the journal_entries web app, written once: under /journal_entries, its folder's name.

- each route a pattern for @ui.page, and a get_ function for the url of one walk
- a walk's name is not taken by another page of the app, as its route would be the same (settings.WALKS)
"""

# the app's start: which walk (pages/home/home_page.py)
HOME = "/journal_entries"
# a walk's page (pages/walk/walk_page.py), and its review (pages/walk_review/walk_review_page.py)
WALK = HOME + "/{name}"
WALK_REVIEW = WALK + "/review"


def get_walk_url(name: str) -> str:
    """The url of the walk's page, such as /journal_entries/morning."""
    return WALK.format(name=name)


def get_walk_review_url(name: str) -> str:
    """The url of the walk's review page, such as /journal_entries/morning/review."""
    return WALK_REVIEW.format(name=name)
