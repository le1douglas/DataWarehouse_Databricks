# for good: a deleted file cannot be brought back, as a dropped table can
import argparse

from databricks.sdk import WorkspaceClient

from _shared.schema_prefix import SchemaPrefix
from reset_database._shared.only_dev import refuse_unless_dev


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--schema-prefix", required=True)
    arguments = parser.parse_args()

    deleted = delete_landing_files(WorkspaceClient(), arguments.schema_prefix)
    print(f"{deleted} file(s) deleted from the landing volumes")


def delete_landing_files(client: WorkspaceClient, schema_prefix: str) -> int:
    refuse_unless_dev("schema_prefix", schema_prefix, "dev.dev")
    prefix = SchemaPrefix.parse(schema_prefix)
    landing = f"{prefix.schema_start}_landing"
    volumes = list(client.volumes.list(catalog_name=prefix.catalog, schema_name=landing))
    return sum(_delete_contents(client, f"/Volumes/{prefix.catalog}/{landing}/{volume.name}") for volume in volumes)


def _delete_contents(client: WorkspaceClient, folder: str) -> int:
    # the files api deletes only an empty folder. the listing is read whole first: it comes in pages
    deleted = 0
    for entry in list(client.files.list_directory_contents(folder)):
        if entry.path is None:
            raise RuntimeError(f"Databricks listed an entry of {folder} without its path")
        if entry.is_directory:
            deleted += _delete_contents(client, entry.path)
            client.files.delete_directory(entry.path)
        else:
            client.files.delete(entry.path)
            print(f"deleted {entry.path}")
            deleted += 1
    return deleted
