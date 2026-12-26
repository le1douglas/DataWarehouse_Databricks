import pytest

import check_table_columns
from check_table_columns import describe_difference, read_ddl_tables


def test_the_ddl_is_read_whole():
    tables = read_ddl_tables(check_table_columns.DDL.read_text(encoding="utf-8"))
    assert tables["_control.ctl_loads"] == ["load_id", "dataset", "state", "recorded_at", "uri", "content_hash"]
    assert "_bronze.brnz_plants_batches" in tables


def test_a_ddl_written_otherwise_is_refused():
    with pytest.raises(ValueError, match="not written as this check reads it"):
        read_ddl_tables("CREATE TABLE IF NOT EXISTS bronze.brnz_x (row_id STRING);")


@pytest.mark.parametrize(
    ("in_table", "difference"),
    [
        (["b", "a"], None),
        (["a"], "t: it lacks b"),
        (["a", "b", "c"], "t: it has c, which create_tables.sql does not"),
        (["a", "c"], "t: it lacks b; it has c, which create_tables.sql does not"),
    ],
)
def test_the_difference_names_the_columns(in_table, difference):
    assert describe_difference("t", ["a", "b"], in_table) == difference


def test_a_table_that_lacks_a_column_fails_and_a_new_one_does_not(monkeypatch, capsys):
    in_catalog = {"prod.prod_bronze.brnz_old": ["row_id"], "prod.prod_bronze.brnz_new": None}
    ddl = {"_bronze.brnz_old": ["row_id", "humidity"], "_bronze.brnz_new": ["row_id"]}
    monkeypatch.setattr("sys.argv", ["check_table_columns.py", "prod.prod"])
    monkeypatch.setattr(check_table_columns, "read_ddl_tables", lambda _: ddl)
    monkeypatch.setattr(check_table_columns, "read_table_columns", in_catalog.get)
    with pytest.raises(SystemExit) as stopped:
        check_table_columns.main()
    assert stopped.value.code
    printed = capsys.readouterr().out
    assert "::error::prod.prod_bronze.brnz_old: it lacks humidity" in printed
    assert "prod.prod_bronze.brnz_new: not there yet" in printed
