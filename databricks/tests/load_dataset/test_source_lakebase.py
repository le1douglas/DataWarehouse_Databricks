import pytest

from load_dataset.ingest._shared.submission import RefusedAtIngest
from load_dataset.ingest.s2_read_submission import lakebase


def test_get_table_names_the_table_in_the_dataset_schema():
    assert lakebase.get_table("webapps_dev", "journal_entries", "morning") == "webapps_dev.journal_entries.morning"


@pytest.mark.parametrize("name", ["", "Morning", "a.b", "morning;", "../x", "1st", "a b"])
def test_get_table_refuses_a_name_that_is_not_a_tables(name):
    with pytest.raises(RefusedAtIngest, match="is not a table's name"):
        lakebase.get_table("webapps_dev", "journal_entries", name)
