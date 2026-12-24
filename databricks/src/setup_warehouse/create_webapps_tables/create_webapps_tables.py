# python: a sql task runs on the sql warehouse, which does not reach the web apps' database
import argparse

from databricks.sdk import WorkspaceClient

from webapps_tables import create_webapps_tables


def main() -> None:
    parser = argparse.ArgumentParser()
    # projects/<project>/branches/<branch>
    parser.add_argument("--database-branch", required=True)
    parser.add_argument("--webapps-principal", required=True)
    arguments = parser.parse_args()

    create_webapps_tables(WorkspaceClient(), arguments.database_branch, arguments.webapps_principal)
    print(f"the web apps' tables are there, in {arguments.database_branch}")


if __name__ == "__main__":
    main()
