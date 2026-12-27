from typing import cast

import pytest
from pyspark.sql import SparkSession

from _shared.schema_prefix import SchemaPrefix
from load_dataset.ingest import ingest
from load_dataset.ingest._shared.load_request import CheckedRequest, LoadRequest, Source
from load_dataset.ingest._shared.submission import RefusedAtIngest, Submission
from load_dataset.ingest.s1_check_request.check_request import check_request
from load_dataset.ingest.s3_check_submission.check_submission import check_columns

DEV = SchemaPrefix("dev", "dev")


def _make_request(dataset="plants_batches", source="file", source_name="a.csv", allow_overwrite="false") -> LoadRequest:
    return LoadRequest(DEV, "webapps_dev", "a-load", dataset, source, source_name, allow_overwrite)


def test_check_columns_takes_them_in_any_order():
    check_columns(["room", "strain"], "plants_batches", ["strain", "room"])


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
        check_columns(["room", "strain"], "plants_batches", columns)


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


def SparkWithoutTables() -> SparkSession:
    return cast(SparkSession, FakeSpark({}))


def SparkWithBronze() -> SparkSession:
    # bronze has the columns room and strain
    tables = {"`dev`.`dev_bronze`.`brnz_plants_batches`": ["row_id", "load_id", "room", "strain"]}
    return cast(SparkSession, FakeSpark(tables))


def test_bronzes_columns_are_read_without_the_load_metadata_columns():
    assert check_request(SparkWithBronze(), _make_request()).bronze_columns == ["room", "strain"]


@pytest.mark.parametrize(("text", "allowed"), [("true", True), ("false", False), ("True", True), ("FALSE", False)])
def test_check_request_reads_allow_overwrite(text, allowed):
    assert check_request(SparkWithBronze(), _make_request(allow_overwrite=text)).is_overwrite_allowed is allowed


@pytest.mark.parametrize(("text", "source"), [("file", Source.FILE), ("lakebase", Source.LAKEBASE)])
def test_check_request_reads_the_source(text, source):
    assert check_request(SparkWithBronze(), _make_request(source=text)).source is source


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
def test_a_bad_parameter_is_refused_and_recorded_before_the_submission_is_read(
    monkeypatch, source, allow_overwrite, reason
):
    recorded = _record(monkeypatch)
    _never_read(monkeypatch)
    request = _make_request(source=source, allow_overwrite=allow_overwrite)

    with pytest.raises(RefusedAtIngest, match=reason):
        ingest.ingest(SparkWithBronze(), request)

    assert recorded == [(request, "refused_at_ingest", "a.csv", None)]


def _record(monkeypatch) -> list:
    recorded = []
    monkeypatch.setattr(ingest, "record_state", lambda _, *values: recorded.append(values))
    return recorded


def _never_read(monkeypatch) -> None:
    def fail(*_):
        pytest.fail("the submission was read")

    monkeypatch.setattr(ingest, "read_submission", fail)


def test_ingest_refuses_an_unknown_dataset_before_it_reads_the_submission(monkeypatch):
    recorded = _record(monkeypatch)
    _never_read(monkeypatch)

    request = _make_request(dataset="../x")

    with pytest.raises(RefusedAtIngest, match="unknown dataset '../x'"):
        ingest.ingest(SparkWithoutTables(), request)

    assert recorded == [(request, "refused_at_ingest", "a.csv", None)]


def test_a_refusal_of_the_source_is_recorded_with_the_uri_and_the_hash_it_read(monkeypatch):
    recorded = _record(monkeypatch)
    uri = "/Volumes/dev/dev_landing/plants_batches/a.csv"

    def read_submission(*_):
        raise RefusedAtIngest("not utf-8", uri=uri, content_hash="a-hash")

    monkeypatch.setattr(ingest, "read_submission", read_submission)
    with pytest.raises(RefusedAtIngest, match="not utf-8"):
        ingest.ingest(SparkWithBronze(), _make_request())

    assert recorded == [(_make_request(), "refused_at_ingest", uri, "a-hash")]


def test_the_steps_run_in_order_and_landed_is_recorded_only_after_bronze(monkeypatch):
    ran = []
    submission = Submission(
        uri="a-uri", content_hash="a-hash", columns=["room", "strain"], make_rows=lambda: pytest.fail()
    )

    def make_step(name, result):
        def step(*_):
            ran.append(name)
            return result

        return step

    checked = CheckedRequest(["room", "strain"], False, Source.FILE)
    steps = {"check_request": checked, "read_submission": submission, "check_submission": None, "copy_to_bronze": 2}
    for name, result in steps.items():
        monkeypatch.setattr(ingest, name, make_step(name, result))
    monkeypatch.setattr(ingest, "record_state", lambda *values: ran.append(values[2:]))

    ingest.ingest(SparkWithBronze(), _make_request())

    assert ran == [*steps, ("landed", "a-uri", "a-hash")]
