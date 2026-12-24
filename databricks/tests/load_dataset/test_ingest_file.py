import pytest

import ingest_file
from delivery import RefusedAtIngest
from queries import SchemaPrefix


@pytest.mark.parametrize(
    ("line", "header"),
    [
        ("room,strain", ["room", "strain"]),
        ("\ufeffroom,strain\r", ["room", "strain"]),
        ('"room","a, b"', ["room", "a, b"]),
        (" room,strain ", [" room", "strain "]),
        ("", []),
    ],
)
def test_parse_header(line, header):
    assert ingest_file.parse_header(line) == header


def test_get_path_names_the_environments_volume():
    path = ingest_file.get_path(SchemaPrefix("prod", "prod"), "plants_batches", "2026-12-13 batches.csv")
    assert path == "/Volumes/prod/prod_landing/plants_batches/2026-12-13 batches.csv"


@pytest.mark.parametrize(
    ("file_name", "reason"),
    [
        ("", "is empty"),
        ("  ", "is empty"),
        ("../journal_entries/a.csv", "holds /"),
        ("a\\b.csv", r"holds \\"),
        ("*.csv", r"holds \*"),
        ("a[1]{2}?.csv", r"holds \? \[ \] \{ \}"),
        ("_a.csv", "starts with _"),
        (".a.csv", r"starts with \."),
    ],
)
def test_get_path_refuses_a_name_that_is_not_a_bare_one(file_name, reason):
    with pytest.raises(RefusedAtIngest, match=reason):
        ingest_file.get_path(SchemaPrefix("dev", "dev"), "plants_batches", file_name)
