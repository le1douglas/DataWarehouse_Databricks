import pytest

import ingest_lakebase
from refused_at_ingest import RefusedAtIngest


def test_locate_names_the_walks_table_in_the_dataset_schema():
    assert ingest_lakebase.locate("webapps_dev", "journal_entries", "morning") == "webapps_dev.journal_entries.morning"


@pytest.mark.parametrize("walk", ["", "Morning", "a.b", "morning;", "../x", "1st", "a b"])
def test_locate_refuses_a_name_that_is_not_a_walks(walk):
    with pytest.raises(RefusedAtIngest, match="is not a walk's name"):
        ingest_lakebase.locate("webapps_dev", "journal_entries", walk)
