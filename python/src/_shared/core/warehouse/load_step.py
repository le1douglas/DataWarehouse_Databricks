"""The steps of a load of a file, from the states of its run of load_dataset and of the run's tasks: what a page shows
while the load runs.

- read from Airflow's task states, not from dw_control.ctl_loads: the webapps never read the database, and ctl_loads
  has no state for a step still running or a load still queued
- a step done is its ctl_loads state written: ingest lands the load in the same transaction as its rows, accepted and
  published raise when their row is not there
- how the load ended, refused or failed, is the report's (load_outcome.py), not a step's: the refused and failed tasks
  are not read, as they succeed with nothing written when an earlier step ended the load
- nothing of Airflow's REST API (load_dataset.py) nor of how a page shows a step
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

# the run's state while it waits for another load to end: load_dataset runs one load at a time (max_active_runs)
_QUEUED_RUN_STATE = "queued"
# the tasks of each step after the wait, by its description, in the order they run
# - move_draft: the draft copied to the landing volume, then deleted. none for a file placed by hand, which no web
#   app follows
# - make_load_id with ingest: a moment long
# - accepted and published with their builds: the step is done once its ctl_loads state is written
# - report_failures: it reads what the load ended with, once every task that ends it has run
_STEP_TASK_IDS = {
    "Sending the file": ("move_draft",),
    "Uploading to database": ("make_load_id", "ingest"),
    "Running Tests": ("audit", "accepted"),
    "Publishing for reports": ("publish", "published"),
    "Reading the upload result": ("report_failures",),
}
_WAIT_DESCRIPTION = "In queue for upload"
# the task states that end a task without running it: a task before it failed
_NOT_RUN_STATES = ("upstream_failed", "skipped", "removed")


@dataclass(frozen=True)
class LoadStep:
    """A step of a load.

    - description: what the step does, in words
    - status: where it stands (LoadStepStatus)
    """

    description: str
    status: LoadStepStatus


def read_load_steps(run_state: str, task_states: dict[str, str | None]) -> tuple[LoadStep, ...]:
    """Every step of the load, in order, from its run's state and its tasks' states by task id: none before a task is
    scheduled, as Airflow sends it. A task not in task_states is not scheduled yet."""
    wait = LoadStep(_WAIT_DESCRIPTION, "running" if run_state == _QUEUED_RUN_STATE else "done")
    return (
        wait,
        *(
            LoadStep(description, _read_step_status([task_states.get(task_id) for task_id in task_ids]))
            for description, task_ids in _STEP_TASK_IDS.items()
        ),
    )


def _read_step_status(states: list[str | None]) -> LoadStepStatus:
    """A step's status from its tasks' states.

    - a failed task first: the step failed, whatever its other tasks
    - not run: a task before the step failed
    - between two of its tasks, one done and the next not started yet: still running
    - any other state, such as queued, up_for_retry or deferred: started, so running
    """
    if "failed" in states:
        return "failed"
    if all(state == "success" for state in states):
        return "done"
    if all(state in _NOT_RUN_STATES for state in states):
        return "skipped"
    if all(state is None for state in states):
        return "pending"
    return "running"


# the steps of a load just started, before its run is first looked at: waiting for its turn, the others pending
# - after _read_step_status, which it runs as the module loads
FIRST_LOAD_STEPS = read_load_steps(_QUEUED_RUN_STATE, {})
