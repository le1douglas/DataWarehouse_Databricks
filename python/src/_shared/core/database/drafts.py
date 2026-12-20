"""The web apps' drafts in their database, one row per draft: its dataset, its name, and its csv as text
(work_in_progress_csv.py). Every call may raise a DatabaseError (lakebase.py)."""

from collections.abc import Callable

from _shared.core.database import lakebase


def read(dataset: str, name: str) -> str | None:
    """The draft's csv. None when there is no such draft."""
    rows = lakebase.execute("select content from webapps.drafts where dataset = %s and name = %s", (dataset, name))
    return rows[0][0] if rows else None


def add(dataset: str, name: str, content: str) -> None:
    """Adds the draft. One that is there already, such as made by another page meanwhile, is left as it is."""
    lakebase.execute(
        "insert into webapps.drafts (dataset, name, content) values (%s, %s, %s) on conflict do nothing",
        (dataset, name, content),
    )


def change(dataset: str, name: str, make_content: Callable[[str], str]) -> bool:
    """Replaces the draft's csv with what make_content makes of it. False when there is no such draft.

    - written only over the csv it was made from: changed by another page or server in between, it is read and made
      again, so no change undoes another's
    """
    while (content := read(dataset, name)) is not None:
        written = lakebase.execute(
            "update webapps.drafts set content = %s, saved_at = now() "
            "where dataset = %s and name = %s and content = %s returning true",
            (make_content(content), dataset, name, content),
        )
        if written:
            return True
    return False


def delete(dataset: str, name: str) -> None:
    """Deletes the draft, when there is one."""
    lakebase.execute("delete from webapps.drafts where dataset = %s and name = %s", (dataset, name))
