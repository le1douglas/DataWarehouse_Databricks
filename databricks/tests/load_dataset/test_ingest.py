import pytest

import ingest
from refused_at_ingest import RefusedAtIngest


def test_each_source_locates_its_own_delivery():
    file = ingest.pick_source("file", "dev.dev", "webapps_dev", "plants_batches", "a.csv")
    walk = ingest.pick_source("lakebase", "dev.dev", "webapps_dev", "journal_entries", "morning")
    assert file.locate() == "/Volumes/dev/dev_landing/plants_batches/a.csv"
    assert walk.locate() == "webapps_dev.journal_entries.morning"


@pytest.mark.parametrize("source", ["", "File", "api"])
def test_an_unknown_source_is_refused_as_it_locates(source):
    picked = ingest.pick_source(source, "dev.dev", "webapps_dev", "plants_batches", "a.csv")
    with pytest.raises(RefusedAtIngest, match="unknown source"):
        picked.locate()
