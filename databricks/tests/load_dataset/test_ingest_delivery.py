import pytest

import ingest_delivery
from ingest_delivery import Source
from refused_at_ingest import RefusedAtIngest


def test_check_columns_takes_them_in_any_order():
    ingest_delivery.check_columns(["room", "strain"], "plants_batches", ["strain", "room"])


@pytest.mark.parametrize(
    ("columns", "reason"),
    [
        (["room"], r"missing \['strain'\]"),
        (["room", "strain", "row_id"], r"not in bronze \['row_id'\]"),
        (["room", "strain", "room"], r"twice \['room'\]"),
        (["Room", "strain"], r"missing \['room'\]; not in bronze \['Room'\]"),
        ([], r"missing \['room', 'strain'\]"),
    ],
)
def test_check_columns_refuses_and_says_why(columns, reason):
    with pytest.raises(RefusedAtIngest, match=reason):
        ingest_delivery.check_columns(["room", "strain"], "plants_batches", columns)


@pytest.mark.parametrize(("text", "allowed"), [("true", True), ("false", False), ("True", True), ("FALSE", False)])
def test_parse_allow_overwrite(text, allowed):
    assert ingest_delivery.parse_allow_overwrite(text) is allowed


@pytest.mark.parametrize("text", ["", "yes", "1", " true"])
def test_parse_allow_overwrite_refuses_anything_else(text):
    with pytest.raises(RefusedAtIngest, match="allow_overwrite is"):
        ingest_delivery.parse_allow_overwrite(text)


class SparkWithoutTables:
    # every query finds nothing
    def sql(self, text, args):
        return self

    def collect(self):
        return []


class SparkWithBronze:
    # bronze has the columns room and strain. any other query finds nothing
    def sql(self, text, args):
        self._rows = [{"column_name": name} for name in ("row_id", "load_id", "room", "strain")]
        if "information_schema" not in text:
            self._rows = []
        return self

    def collect(self):
        return self._rows


def _record(monkeypatch) -> list:
    recorded = []
    monkeypatch.setattr(ingest_delivery.ctl_loads, "insert_load", lambda _, *values: recorded.append(values))
    return recorded


def test_ingest_refuses_an_unknown_dataset_before_it_locates_the_delivery(monkeypatch):
    recorded = _record(monkeypatch)
    source = Source(lambda: pytest.fail("the delivery was located"), lambda *_: pytest.fail("it was read"))

    with pytest.raises(RefusedAtIngest, match="unknown dataset '../x'"):
        ingest_delivery.ingest(SparkWithoutTables(), "dev.dev", "../x", "a-load", "false", source, "a.csv")

    reason = "unknown dataset '../x': no bronze table brnz_../x"
    assert recorded == [("dev.dev", "a-load", "../x", "refused_at_ingest", "a.csv", None, reason)]


def test_a_refusal_of_the_source_is_recorded_with_the_uri_and_the_hash_it_read(monkeypatch):
    recorded = _record(monkeypatch)

    def read(spark, uri):
        raise RefusedAtIngest("not utf-8", "a-hash")

    source = Source(lambda: "/Volumes/dev/dev_landing/plants_batches/a.csv", read)
    with pytest.raises(RefusedAtIngest, match="not utf-8"):
        ingest_delivery.ingest(SparkWithBronze(), "dev.dev", "plants_batches", "a-load", "true", source, "a.csv")

    uri = "/Volumes/dev/dev_landing/plants_batches/a.csv"
    assert recorded == [("dev.dev", "a-load", "plants_batches", "refused_at_ingest", uri, "a-hash", "not utf-8")]
