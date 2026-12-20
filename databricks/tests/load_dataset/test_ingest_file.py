import pytest

import ingest_file
from refused_at_ingest import RefusedAtIngest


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


def test_check_header_takes_the_columns_in_any_order():
    ingest_file.check_header(["room", "strain"], "plants_batches", ["strain", "room"])


@pytest.mark.parametrize(
    ("header", "reason"),
    [
        (["room"], r"missing \['strain'\]"),
        (["room", "strain", "row_id"], r"not in bronze \['row_id'\]"),
        (["room", "strain", "room"], r"twice \['room'\]"),
        (["Room", "strain"], r"missing \['room'\]; not in bronze \['Room'\]"),
        ([], r"missing \['room', 'strain'\]"),
    ],
)
def test_check_header_refuses_and_says_why(header, reason):
    with pytest.raises(RefusedAtIngest, match=reason):
        ingest_file.check_header(["room", "strain"], "plants_batches", header)


class SparkWithoutTables:
    # every query finds nothing
    def sql(self, text, args):
        return self

    def collect(self):
        return []


def test_ingest_refuses_an_unknown_dataset_before_it_makes_a_path(monkeypatch):
    recorded = []
    monkeypatch.setattr(ingest_file.landing, "get_path", lambda *_: pytest.fail("a path was made"))
    monkeypatch.setattr(ingest_file.ctl_loads, "insert_load", lambda _, *values: recorded.append(values))

    with pytest.raises(RefusedAtIngest, match="unknown dataset '../x'"):
        ingest_file.ingest(SparkWithoutTables(), "dev.dev", "../x", "a-load", "a.csv")

    reason = "unknown dataset '../x': no bronze table brnz_../x"
    assert recorded == [("dev.dev", "a-load", "../x", "refused_at_ingest", "a.csv", None, reason)]
