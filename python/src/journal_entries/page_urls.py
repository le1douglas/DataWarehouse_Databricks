"""A walk's name must not be taken by another page of the app, as its route would be the same."""

HOME = "/journal_entries"
WALK = HOME + "/{name}"
WALK_REVIEW = WALK + "/review"


def get_walk_url(name: str) -> str:
    return WALK.format(name=name)


def get_walk_review_url(name: str) -> str:
    return WALK_REVIEW.format(name=name)
