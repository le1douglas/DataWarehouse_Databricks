# lakeflow jobs has no lock across jobs: a load started after this check is not seen
import argparse

from databricks.sdk import WorkspaceClient


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--load-job-id", type=int, required=True)
    arguments = parser.parse_args()

    runs = list(WorkspaceClient().jobs.list_runs(job_id=arguments.load_job_id, active_only=True))
    if runs:
        pages = "\n".join(run.run_page_url or str(run.run_id) for run in runs)
        raise RuntimeError(f"{len(runs)} run(s) of load_dataset queued or running, try again after:\n{pages}")
    print("no run of load_dataset is queued or running")


if __name__ == "__main__":
    main()
