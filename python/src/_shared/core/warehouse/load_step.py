"""The steps of a load of a file, from the states of its run of load_dataset and of the run's tasks: what a page shows
while the load runs.

- read from the run's task states, not from control.ctl_loads, which has no state for a step still running or a load
  still queued
- a step done is its ctl_loads state written: ingest writes landed itself, and record_accepted and record_published
  fail when the load cannot reach their state
- how the load ended, refused or failed, is the report's (load_outcome.py), not a step's: the tasks record_refused and
  record_failed are not read, as they succeed with nothing written when an earlier step ended the load
- nothing of Databricks' REST API (databricks_api.py) nor of how a page shows a step
"""

from dataclasses import dataclass
from typing import Literal

# a step's status
# - pending: not started
# - running: one of its tasks has started, or its run waits for its turn
# - done: every task of it succeeded
# - failed: a task of it failed
# - skipped: it will not run, as a step before it failed
type LoadStepStatus = Literal["pending", "running", "done", "failed", "skipped"]

# the run's state while it waits for another load to end: load_dataset runs one load at a time (max_concurrent_runs)
_QUEUED_RUN_STATE = "QUEUED"
# the tasks of each step after the wait, by its description, in the order they run
# (databricks/resources/load_dataset.job.yml)
# - record_accepted and record_published with their builds: the step is done once its ctl_loads state is written
# - report_failures: it reads what the load ended with, once every task that ends it has run
_STEP_TASKS = {
    "Uploading to database": ("ingest",),
    "Running Tests": ("audit", "record_accepted"),
    "Publishing for reports": ("publish", "record_published"),
    "Reading the upload result": ("report_failures",),
}
_WAIT_DESCRIPTION = "In queue for upload"
# the states of a task that waits for the tasks before it, or for its run's turn
_NOT_STARTED_STATES = ("BLOCKED", "WAITING", "QUEUED")
# the results of a task that ended without success
_FAILED_STATES = ("FAILED", "TIMEDOUT", "CANCELED")
# the results of a task that never ran, as one before it failed or the run was canceled
_NOT_RUN_STATES = ("UPSTREAM_FAILED", "UPSTREAM_CANCELED", "EXCLUDED")


@dataclass(frozen=True)
class LoadStep:
    """A step of a load.

    - description: what the step does, in words
    - status: where it stands (LoadStepStatus)
    """

    description: str
    status: LoadStepStatus


def read_load_steps(run_state: str, task_states: dict[str, str]) -> tuple[LoadStep, ...]:
    """Every step of the load, in order, from its run's state and its tasks' states by task (JobRun). A task not in
    task_states has not started."""
    wait = LoadStep(_WAIT_DESCRIPTION, "running" if run_state == _QUEUED_RUN_STATE else "done")
    return (
        wait,
        *(
            LoadStep(description, _read_step_status([task_states.get(task, "BLOCKED") for task in tasks]))
            for description, tasks in _STEP_TASKS.items()
        ),
    )


def _read_step_status(states: list[str]) -> LoadStepStatus:
    """A step's status from its tasks' states.

    - a failed task first: the step failed, whatever its other tasks
    - not run: a task before the step failed
    - between two of its tasks, one done and the next not started yet: still running
    - any other state, such as PENDING, its compute starting: started, so running
    """
    if any(state in _FAILED_STATES for state in states):
        return "failed"
    if all(state == "SUCCESS" for state in states):
        return "done"
    if all(state in _NOT_RUN_STATES for state in states):
        return "skipped"
    if all(state in _NOT_STARTED_STATES for state in states):
        return "pending"
    return "running"


# the steps of a load just started, before its run is first looked at: waiting for its turn, the others pending
# - after _read_step_status, which it runs as the module loads
FIRST_LOAD_STEPS = read_load_steps(_QUEUED_RUN_STATE, {})
