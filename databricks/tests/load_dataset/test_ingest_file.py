import pytest

import ingest_file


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
