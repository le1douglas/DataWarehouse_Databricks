# a task of the job reset_database (databricks/resources/setup_warehouse.yml): every file of dev's landing volumes
# deleted, whoever put it there
# - the volumes are the bundle's (databricks/databricks.yml) and stay, empty. found in the schema, so a new dataset's
#   is emptied too
# - for good: a deleted file cannot be brought back, as a dropped table can for 7 days
# - before the drops: a failure here leaves the tables as they were, and the next reset deletes the files that are left
# - not the web apps' drafts, which are in their own database, lakebase's
import argparse

from databricks.sdk import WorkspaceClient


def delete_contents(client: WorkspaceClient, folder: str) -> int:
    # every file and folder in the folder, not the folder itself. returns how many files
    # - the files api deletes only an empty folder, so what is in one goes first
    # - the listing is read whole before anything is deleted: it comes in pages
    deleted = 0
    for entry in list(client.files.list_directory_contents(folder)):
        if entry.is_directory:
            deleted += delete_contents(client, entry.path)
            client.files.delete_directory(entry.path)
        else:
            client.files.delete(entry.path)
            print(f"deleted {entry.path}")
            deleted += 1
    return deleted


def delete_landing_files(client: WorkspaceClient, schema_prefix: str) -> int:
    # every volume of the landing schema emptied. refused for any schema_prefix but dev.dev, as the drops are
    if schema_prefix != "dev.dev":
        raise ValueError(f"schema_prefix {schema_prefix}: only dev is reset")
    volumes = list(client.volumes.list(catalog_name="dev", schema_name="dev_landing"))
    return sum(delete_contents(client, f"/Volumes/dev/dev_landing/{volume.name}") for volume in volumes)


def main() -> None:
    parser = argparse.ArgumentParser()
    # the catalog and the start of its schemas' names, as in the ddl
    parser.add_argument("--schema-prefix", required=True)
    arguments = parser.parse_args()

    deleted = delete_landing_files(WorkspaceClient(), arguments.schema_prefix)
    print(f"{deleted} file(s) deleted from the landing volumes")


if __name__ == "__main__":
    main()
