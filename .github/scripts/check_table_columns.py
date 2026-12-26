# create_tables.sql leaves a table that exists as it is, so a column added there never reaches one: found here, before
# the deploy changes anything. only python's standard library, as the workflows install no package
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DDL = Path(__file__).parents[2] / "databricks/src/setup_warehouse/create_tables/create_tables.sql"


def read_ddl_tables(ddl: str) -> dict[str, list[str]]:
    """Each table's columns, by its name after the schema prefix, such as _bronze.brnz_plants_batches."""
    tables = re.findall(
        r"^CREATE TABLE [^\n]*:schema_prefix \|\| '(\S+)'\) \(\n(.*?)\n\)", ddl, re.DOTALL | re.MULTILINE
    )
    columns = {name: re.findall(r"^    (\w+) ", body, re.MULTILINE) for name, body in tables}
    if not columns or len(columns) != ddl.count("CREATE TABLE ") or not all(columns.values()):
        raise ValueError("create_tables.sql is not written as this check reads it")
    return columns


def describe_difference(table: str, in_ddl: list[str], in_table: list[str]) -> str | None:
    missing = [name for name in in_ddl if name not in in_table]
    extra = [name for name in in_table if name not in in_ddl]
    if not missing and not extra:
        return None
    parts = [f"it lacks {', '.join(missing)}"] if missing else []
    parts += [f"it has {', '.join(extra)}, which create_tables.sql does not"] if extra else []
    return f"{table}: {'; '.join(parts)}"


def read_table_columns(table: str) -> list[str] | None:
    """None when there is no such table."""
    if not _run_databricks("tables", "exists", table)["table_exists"]:
        return None
    return [column["name"] for column in _run_databricks("tables", "get", table)["columns"]]


def _run_databricks(*arguments: str) -> dict:
    answer = subprocess.run(
        ["databricks", *arguments, "--output", "json"], stdout=subprocess.PIPE, text=True, check=True
    )
    return json.loads(answer.stdout)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("schema_prefix", help="the catalog and the start of its schemas' names, such as prod.prod")
    schema_prefix = parser.parse_args().schema_prefix

    differences = []
    for name, in_ddl in read_ddl_tables(DDL.read_text(encoding="utf-8")).items():
        table = f"{schema_prefix}{name}"
        in_table = read_table_columns(table)
        if in_table is None:
            print(f"{table}: not there yet, setup_warehouse makes it")
        elif difference := describe_difference(table, in_ddl, in_table):
            differences.append(difference)
        else:
            print(f"{table}: the same columns")
    for difference in differences:
        print(f"::error::{difference}")
    if differences:
        sys.exit("alter the tables, then re-run the failed jobs (databricks/README.md, A column added to a table)")


if __name__ == "__main__":
    main()
