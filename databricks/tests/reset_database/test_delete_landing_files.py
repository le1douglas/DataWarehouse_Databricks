from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from reset_database.delete_landing_files.delete_landing_files import delete_landing_files

LANDING = "/Volumes/dev/dev_landing"


def _make_client(folders: dict[str, list[tuple[str, bool]]]) -> MagicMock:
    # the volumes are the folders right under the landing schema
    client = MagicMock()
    names = [path.removeprefix(f"{LANDING}/") for path in folders]
    client.volumes.list.return_value = [SimpleNamespace(name=name) for name in names if "/" not in name]
    client.files.list_directory_contents.side_effect = lambda folder: iter(
        SimpleNamespace(path=f"{folder}/{name}", is_directory=is_directory) for name, is_directory in folders[folder]
    )
    return client


def test_every_file_of_every_volume_is_deleted_and_a_folder_after_what_is_in_it():
    client = _make_client(
        {
            f"{LANDING}/plants_batches": [("a.csv", False), ("old", True)],
            f"{LANDING}/plants_batches/old": [("b.csv", False)],
            f"{LANDING}/journal_entries": [],
            f"{LANDING}/grosens_readings": [("c.csv", False)],
        }
    )

    assert delete_landing_files(client, "dev.dev") == 3

    deletes = [(name, args[0]) for name, args, _ in client.files.method_calls if name.startswith("delete")]
    assert deletes == [
        ("delete", f"{LANDING}/plants_batches/a.csv"),
        ("delete", f"{LANDING}/plants_batches/old/b.csv"),
        ("delete_directory", f"{LANDING}/plants_batches/old"),
        ("delete", f"{LANDING}/grosens_readings/c.csv"),
    ]


def test_an_entry_without_a_path_stops_the_task():
    client = _make_client({f"{LANDING}/plants_batches": []})
    client.files.list_directory_contents.side_effect = lambda _: iter([SimpleNamespace(path=None, is_directory=False)])
    with pytest.raises(RuntimeError, match=f"an entry of {LANDING}/plants_batches without its path"):
        delete_landing_files(client, "dev.dev")
    client.files.delete.assert_not_called()


@pytest.mark.parametrize("schema_prefix", ["prod.prod", "dev.prod", "", "dev"])
def test_any_other_environment_is_refused_before_a_call(schema_prefix):
    client = MagicMock()
    with pytest.raises(ValueError, match="only dev is reset"):
        delete_landing_files(client, schema_prefix)
    assert client.mock_calls == []
