# dev's catalog brought back to new (dag reset_database)
# - imported as utils.dev_reset.reset: the dags folder is on the python path
import os

from utils.database import connect, query, read_query

# the queries, in sql/ next to this file
_RELATIONS = read_query(__file__, "relations")

# the only catalog that may be reset
_DEV_CATALOG = "dev"


def assert_dev(action: str) -> None:
    # raises outside dev: the catalog is the one the dags write to (DBT_CATALOG, docker/compose.yaml)
    # action: what is refused, for the message, such as "the warehouse is reset"
    catalog = os.environ["DBT_CATALOG"]
    if catalog != _DEV_CATALOG:
        raise RuntimeError(f"catalog {catalog}: {action} only in {_DEV_CATALOG}")


def _quote(name: str) -> str:
    # a name from information_schema, quoted for databricks sql: a backtick inside it written twice
    return "`" + name.replace("`", "``") + "`"


def reset_warehouse() -> None:
    # every table and view of the warehouse's schemas dropped: bronze and ctl_loads too, so every load is gone
    # - the schemas and the landing volumes stay: they are the bundle's, which airflow cannot deploy again. the files
    #   in the volumes stay, to be loaded again
    # - a dropped table takes the foreign keys that point at it along, and can be undropped for 7 days
    # - one statement at a time, each committed on its own: a failure leaves the rest, and the next reset drops them
    assert_dev("the warehouse is reset")
    with connect() as connection:
        relations = query(connection, _RELATIONS)
        for relation in relations:
            kind = "view" if relation["is_view"] else "table"
            name = f"{_quote(relation['table_schema'])}.{_quote(relation['table_name'])}"
            query(connection, f"drop {kind} if exists {name}")
    print(f"{len(relations)} tables and views dropped from {os.environ['DBT_CATALOG']}'s dw_ schemas")
