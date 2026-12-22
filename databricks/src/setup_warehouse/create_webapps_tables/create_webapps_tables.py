# a task of the job setup_warehouse (databricks/resources/setup_warehouse.job.yml): the web apps' tables in their own
# database, and their app's grants on them (webapps_tables.py)
# - in python: a sql task runs on the sql warehouse, which does not reach that database
# - signs in as whoever runs the job, the pipeline's service principal: the tables are its own
import argparse

from databricks.sdk import WorkspaceClient

from webapps_tables import create_webapps_tables


def main() -> None:
    parser = argparse.ArgumentParser()
    # the environment's branch, projects/<project>/branches/<branch>
    parser.add_argument("--database-branch", required=True)
    parser.add_argument("--webapps-principal", required=True)
    arguments = parser.parse_args()

    create_webapps_tables(WorkspaceClient(), arguments.database_branch, arguments.webapps_principal)
    print(f"the web apps' tables are there, in {arguments.database_branch}")


if __name__ == "__main__":
    main()
