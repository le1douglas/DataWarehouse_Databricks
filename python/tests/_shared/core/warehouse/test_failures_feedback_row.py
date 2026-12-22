import json

import pytest

from _shared.core.warehouse.failures_feedback_row import read_failures_feedback_rows


def make_row(field: str | None = "absolute_position", **values) -> dict[str, str | None]:
    """A row of sql/failures_rows.sql, as the warehouse returns it: every value as text."""
    sources = {
        "absolute_position": {"room": "A", "bench": "1", "spot": "x"},
        "local_date": {"date_time": "2026-12-01T10:00Z"},
    }
    failing = {"absolute_position": None, "local_date": None, "ph": 5.8}
    row = {
        "record_index": "3",
        "test_status": "fail",
        "test_description": "the position does not exist",
        "field": field,
        "field_sources": None if field is None else json.dumps({c: sources.get(c, {}) for c in field.split(", ")}),
        "failing_row": json.dumps(failing),
    }
    return row | values


def test_read_failures_feedback_rows_traces_each_column():
    (failure,) = read_failures_feedback_rows([make_row(field="absolute_position, local_date")])
    assert failure.record_index == 3
    assert failure.status == "fail"
    assert failure.get_cells() == ("room", "bench", "spot", "date_time")
    assert failure.fields["local_date"].sent == {"date_time": "2026-12-01T10:00Z"}
    assert failure.fields["absolute_position"].value is None


def test_read_failures_feedback_rows_keeps_the_value_staging_judged():
    (failure,) = read_failures_feedback_rows([make_row(field="ph")])
    assert failure.fields["ph"].value == 5.8
    # a column made from none of the walk's columns: nothing to trace
    assert failure.fields["ph"].sent == {}


def test_read_failures_feedback_rows_a_whole_row():
    (failure,) = read_failures_feedback_rows([make_row(field=None)])
    assert failure.is_whole_row()
    assert failure.get_cells() == ()


def test_read_failures_feedback_rows_a_column_not_in_the_failing_row_raises():
    with pytest.raises(KeyError):
        read_failures_feedback_rows([make_row(field="nope")])
