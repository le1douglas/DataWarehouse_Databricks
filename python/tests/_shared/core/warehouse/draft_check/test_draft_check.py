import json

import pytest

from _shared.core.warehouse.draft_check.compiled_draft_tests import CompiledDraftTestsError, read_compiled_draft_tests
from _shared.core.warehouse.draft_check.draft_check import (
    DraftCheckError,
    make_draft_parameter,
    make_statement,
    read_check,
)

STAGING_ID = "model.data_build_tool.stg_readings"


def make_test(name: str, column: str | None = None, severity: str = "ERROR", **arguments) -> dict:
    return {
        "resource_type": "test",
        "name": f"{name}_stg_readings",
        "column_name": column,
        "compiled_code": f"select * from stg where {name}",
        "depends_on": {"nodes": [STAGING_ID]},
        "test_metadata": {
            "name": name,
            "kwargs": {"column_name": column, "model": "{{ ref('stg_readings') }}"} | arguments,
        },
        "config": {"severity": severity, "meta": {"description": f"{name} failed"}},
    }


MANIFEST = {
    "nodes": {
        STAGING_ID: {
            "resource_type": "model",
            "name": "stg_readings",
            "columns": {"row_id": {}, "local_date": {}, "room": {}, "ec_min": {}, "ec_max": {}},
        },
        "test.a": make_test("not_null_with_context", "room"),
        "test.b": make_test("pair", column_A="ec_max", column_B="ec_min", or_equal=True),
        "test.c": make_test("row_count", compare_model="ref('ref_rooms')"),
        "test.d": make_test("warn_overwritten_rows"),
        "test.e": make_test("unique_with_context", "row_id"),
        "test.other": make_test("not_null") | {"depends_on": {"nodes": ["model.data_build_tool.stg_other"]}},
    }
}
LINEAGE = [
    {"child_node_unique_id": STAGING_ID, "child_column_name": "local_date", "parent_column_name": "date_time"},
    {"child_node_unique_id": STAGING_ID, "child_column_name": "room", "parent_column_name": "room"},
    {"child_node_unique_id": STAGING_ID, "child_column_name": "ec_min", "parent_column_name": "ec_min"},
    {"child_node_unique_id": STAGING_ID, "child_column_name": "ec_max", "parent_column_name": "ec_max"},
    {"child_node_unique_id": STAGING_ID, "child_column_name": "row_id", "parent_column_name": "row_id"},
    {"child_node_unique_id": "model.data_build_tool.stg_other", "child_column_name": "x", "parent_column_name": "x"},
]
DRAFT_ROWS = {
    0: {"date_time": "2026-12-23T10:00:00+01:00", "room": "1.30", "ec_min": "3", "ec_max": "2"},
    1: {"date_time": "2026-12-23T10:01:00+01:00", "room": "", "ec_min": "1", "ec_max": "2"},
}


def result_row(test_name: str, **values) -> dict[str, str]:
    compiled_tests = read_compiled_draft_tests(MANIFEST, LINEAGE, "readings")
    place = next(place for place, test in enumerate(compiled_tests.tests) if test.name == test_name)
    return {"test_place": str(place), "failing_row": json.dumps(values)}


def test_read_checks_takes_the_tests_of_the_datasets_staging_only():
    compiled_tests = read_compiled_draft_tests(MANIFEST, LINEAGE, "readings")
    assert [test.name for test in compiled_tests.tests] == [
        "not_null_with_context",
        "pair",
        "row_count",
        "warn_overwritten_rows",
        "unique_with_context",
    ]
    assert compiled_tests.lineage["local_date"] == ("date_time",)
    assert "x" not in compiled_tests.lineage


def test_read_checks_names_the_columns_a_tests_arguments_name():
    compiled_tests = read_compiled_draft_tests(MANIFEST, LINEAGE, "readings")
    columns = {test.name: test.columns for test in compiled_tests.tests}
    # in staging's order, not the arguments'
    assert columns["pair"] == ("ec_min", "ec_max")
    assert columns["not_null_with_context"] == ("room",)
    assert columns["row_count"] == ()


def test_read_checks_refuses_a_dataset_without_tests():
    with pytest.raises(CompiledDraftTestsError):
        read_compiled_draft_tests(MANIFEST, LINEAGE, "nothing")


def test_read_checks_refuses_a_lineage_without_a_columns_name():
    lineage = [{"child_node_unique_id": STAGING_ID, "child_column_name": "room", "parent_column_name": None}]
    with pytest.raises(CompiledDraftTestsError, match="a column without a name"):
        read_compiled_draft_tests(MANIFEST, lineage, "readings")


def test_read_checks_refuses_a_severity_dbt_does_not_write():
    manifest = {"nodes": MANIFEST["nodes"] | {"test.a": make_test("not_null_with_context", "room", severity="fatal")}}
    with pytest.raises(CompiledDraftTestsError, match="fatal"):
        read_compiled_draft_tests(manifest, LINEAGE, "readings")


def test_make_statement_wraps_every_test_as_json():
    statement = make_statement(read_compiled_draft_tests(MANIFEST, LINEAGE, "readings"))
    assert statement.count("union all") == 4
    assert "map('ignoreNullFields', 'false')" in statement


def test_make_draft_parameter_gives_each_row_its_record_index_as_text():
    rows = json.loads(make_draft_parameter({0: {"room": "1.30", "ph": ""}, 1: {"room": "1.29", "ph": "5.8"}}))
    assert rows == [{"record_index": "0", "room": "1.30", "ph": ""}, {"record_index": "1", "room": "1.29", "ph": "5.8"}]


def test_read_check_places_a_failure_on_its_row_and_cells():
    compiled_tests = read_compiled_draft_tests(MANIFEST, LINEAGE, "readings")
    row = result_row("pair", row_id="0", ec_min=3, ec_max=2, room="1.30")

    check = read_check(compiled_tests, [row], DRAFT_ROWS)

    (failure,) = check.failures_rows
    assert failure.record_index == 0
    assert failure.status == "fail"
    assert failure.get_cells() == ("ec_min", "ec_max")
    assert failure.fields["ec_min"].value == 3
    assert failure.fields["ec_min"].sent == {"ec_min": "3"}
    assert not check.passes()


def test_read_check_a_column_from_no_draft_column_highlights_the_whole_row():
    compiled_tests = read_compiled_draft_tests(MANIFEST, LINEAGE, "readings")
    check = read_check(compiled_tests, [result_row("unique_with_context", row_id="1")], DRAFT_ROWS)
    (failure,) = check.failures_rows
    assert failure.is_whole_row()


def test_read_check_a_row_without_row_id_fails_the_draft_once_per_test():
    compiled_tests = read_compiled_draft_tests(MANIFEST, LINEAGE, "readings")
    rows = [result_row("row_count", count=1), result_row("row_count", count=2)]

    check = read_check(compiled_tests, rows, DRAFT_ROWS)

    assert check.failures_rows == []
    assert [failure.description for failure in check.failures_draft] == ["row_count failed"]
    assert not check.passes()


def test_read_check_rows_to_overwrite_are_no_failure():
    compiled_tests = read_compiled_draft_tests(MANIFEST, LINEAGE, "readings")
    rows = [
        result_row("warn_overwritten_rows", row_id="0", local_date="2026-12-23"),
        result_row("warn_overwritten_rows", row_id="1", local_date="2026-12-23"),
    ]

    check = read_check(compiled_tests, rows, DRAFT_ROWS)

    assert check.passes()
    assert check.overwritten == {0: "2026-12-23", 1: "2026-12-23"}
    assert check.get_overwritten_days() == ["2026-12-23"]


def test_read_check_nothing_returned_passes():
    check = read_check(read_compiled_draft_tests(MANIFEST, LINEAGE, "readings"), [], DRAFT_ROWS)
    assert check.passes()
    assert not check.overwritten


@pytest.mark.parametrize(
    "row",
    [
        {"test_place": "99", "failing_row": "{}"},
        {"test_place": None, "failing_row": "{}"},
        {"test_place": "0", "failing_row": None},
    ],
)
def test_read_check_refuses_a_row_not_shaped_as_the_statement(row):
    with pytest.raises(DraftCheckError):
        read_check(read_compiled_draft_tests(MANIFEST, LINEAGE, "readings"), [row], DRAFT_ROWS)
