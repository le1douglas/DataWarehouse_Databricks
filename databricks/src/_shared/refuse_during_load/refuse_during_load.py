# the first task of the jobs setup_warehouse and reset_database (databricks/resources/setup_warehouse.job.yml,
# reset_database.job.yml), in _shared as both run it: it fails, and the job with it, while a run of load_dataset is
# queued or running
# - a setup between a load's audit and publish rebuilds staging without the load, and a reset drops its rows
# - lakeflow jobs has no lock across jobs, so a load started after this check is not seen: never start one during a
#   setup or a reset
import argparse

from databricks.sdk import WorkspaceClient


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--load-job-id", type=int, required=True)
    arguments = parser.parse_args()

    # active: queued, pending, running or terminating
    runs = list(WorkspaceClient().jobs.list_runs(job_id=arguments.load_job_id, active_only=True))
    if runs:
        pages = "\n".join(run.run_page_url or str(run.run_id) for run in runs)
        raise RuntimeError(f"{len(runs)} run(s) of load_dataset queued or running, try again after:\n{pages}")
    print("no run of load_dataset is queued or running")


if __name__ == "__main__":
    main()
