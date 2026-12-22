import pytest

import ingest_delivery
from delivery import RefusedAtIngest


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


class FakeCatalog:
    # the catalog's tables, each a name as ingest quotes it → its columns
    def __init__(self, tables):
        self.tables = tables

    def tableExists(self, name):
        return name in self.tables


class FakeTable:
    def __init__(self, columns):
        self.columns = columns


class FakeSpark:
    def __init__(self, tables):
        self.catalog = FakeCatalog(tables)

    def table(self, name):
        return FakeTable(self.catalog.tables[name])


def SparkWithoutTables():
    return FakeSpark({})


def SparkWithBronze():
    # bronze has the columns room and strain
    return FakeSpark({"`dev`.`dev_bronze`.`brnz_plants_batches`": ["row_id", "load_id", "room", "strain"]})


@pytest.mark.parametrize(("text", "allowed"), [("true", True), ("false", False), ("True", True), ("FALSE", False)])
def test_check_parameters_reads_allow_overwrite(text, allowed):
    bronze, is_overwrite_allowed = ingest_delivery.check_parameters(
        SparkWithBronze(), "dev.dev", "plants_batches", "file", text
    )
    assert bronze == ["room", "strain"]
    assert is_overwrite_allowed is allowed


@pytest.mark.parametrize(
    ("source", "allow_overwrite", "reason"),
    [
        ("file", "", "allow_overwrite is ''"),
        ("file", "yes", "allow_overwrite is 'yes'"),
        ("file", " true", "allow_overwrite is ' true'"),
        ("", "false", "unknown source ''"),
        ("File", "false", "unknown source 'File'"),
        ("api", "false", "unknown source 'api'"),
    ],
)
def test_check_parameters_refuses_and_says_why(source, allow_overwrite, reason):
    with pytest.raises(RefusedAtIngest, match=reason):
        ingest_delivery.check_parameters(SparkWithBronze(), "dev.dev", "plants_batches", source, allow_overwrite)


def _record(monkeypatch) -> list:
    recorded = []
    monkeypatch.setattr(ingest_delivery.ctl_loads, "insert_load", lambda _, *values: recorded.append(values))
    return recorded


def _never_read(monkeypatch) -> None:
    def fail(*_):
        pytest.fail("the delivery was read")

    monkeypatch.setattr(ingest_delivery.ingest_file, "read_delivery", fail)
    monkeypatch.setattr(ingest_delivery.ingest_lakebase, "read_delivery", fail)


def test_ingest_refuses_an_unknown_dataset_before_it_reads_the_delivery(monkeypatch):
    recorded = _record(monkeypatch)
    _never_read(monkeypatch)

    with pytest.raises(RefusedAtIngest, match="unknown dataset '../x'"):
        ingest_delivery.ingest(
            SparkWithoutTables(), "dev.dev", "webapps_dev", "../x", "a-load", "file", "a.csv", "false"
        )

    reason = "unknown dataset '../x': no bronze table brnz_../x"
    assert recorded == [("dev.dev", "a-load", "../x", "refused_at_ingest", "a.csv", None, reason)]


def test_ingest_refuses_an_unknown_source_before_it_reads_the_delivery(monkeypatch):
    recorded = _record(monkeypatch)
    _never_read(monkeypatch)

    with pytest.raises(RefusedAtIngest, match="unknown source 'api'"):
        ingest_delivery.ingest(
            SparkWithBronze(), "dev.dev", "webapps_dev", "plants_batches", "a-load", "api", "a", "true"
        )

    assert [values[3:5] for values in recorded] == [("refused_at_ingest", "a")]


def test_a_refusal_of_the_source_is_recorded_with_the_uri_and_the_hash_it_read(monkeypatch):
    recorded = _record(monkeypatch)
    uri = "/Volumes/dev/dev_landing/plants_batches/a.csv"

    def read_delivery(*_):
        raise RefusedAtIngest("not utf-8", uri=uri, content_hash="a-hash")

    monkeypatch.setattr(ingest_delivery.ingest_file, "read_delivery", read_delivery)
    with pytest.raises(RefusedAtIngest, match="not utf-8"):
        ingest_delivery.ingest(
            SparkWithBronze(), "dev.dev", "webapps_dev", "plants_batches", "a-load", "file", "a.csv", "true"
        )

    assert recorded == [("dev.dev", "a-load", "plants_batches", "refused_at_ingest", uri, "a-hash", "not utf-8")]
