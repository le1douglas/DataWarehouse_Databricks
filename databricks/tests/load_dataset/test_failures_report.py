import pytest

import failures_report

LINEAGE = {"row_id": [], "local_date": ["date_time"], "position": ["room", "bench"], "ml": ["ml"]}


def make_failure(row_id="a", record_index=0, field="ml", status="fail", test_name="not_null"):
    return {
        "row_id": row_id,
        "record_index": record_index,
        "test_name": test_name,
        "test_status": status,
        "test_description": f"{field} is wrong",
        "field": field,
        "failing_row": {"row_id": row_id, "local_date": None, "position": "1-2", "ml": None},
        "source_row": {"date_time": "yesterday", "room": "1", "bench": "2", "ml": "x"},
    }


def test_group_by_record_puts_a_records_failures_together_in_order():
    failures = [make_failure("a", 0), make_failure("a", 0, "local_date", "warn"), make_failure("b", 1)]
    records = failures_report.group_by_record(failures, LINEAGE)
    assert [(record["row_id"], record["record_index"]) for record in records] == [("a", 0), ("b", 1)]
    assert [failure["status"] for failure in records[0]["failures"]] == ["fail", "warn"]


def test_group_by_record_keeps_apart_records_without_an_index():
    failures = [make_failure("a", None), make_failure("b", None)]
    assert len(failures_report.group_by_record(failures, LINEAGE)) == 2


def test_a_field_has_its_value_and_the_text_it_comes_from():
    (record,) = failures_report.group_by_record([make_failure(field="position, local_date")], LINEAGE)
    assert record["failures"][0]["fields"] == {
        "position": {"value": "1-2", "sent": {"room": "1", "bench": "2"}},
        "local_date": {"value": None, "sent": {"date_time": "yesterday"}},
    }


def test_a_test_without_a_field_is_the_whole_row():
    (record,) = failures_report.group_by_record([make_failure(field=None)], {})
    assert record["failures"][0]["fields"] is None


def test_a_field_that_is_not_a_staging_column_raises():
    with pytest.raises(ValueError, match="nope is not a staging column"):
        failures_report.group_by_record([make_failure(field="nope")], LINEAGE)


def test_a_row_without_its_field_raises():
    failure = make_failure()
    del failure["failing_row"]["ml"]
    with pytest.raises(KeyError, match="failing_row has no"):
        failures_report.group_by_record([failure], LINEAGE)


def test_count_replaced_rows_counts_each_row_once():
    replaced = [make_failure(row_id, test_name="warn_overwritten_rows") for row_id in ("a", "a", "b")]
    assert failures_report.count_replaced_rows([*replaced, make_failure("c")]) == 2
