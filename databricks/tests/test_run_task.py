import sys
from types import SimpleNamespace

import run_task


def test_the_task_named_first_runs_with_the_other_arguments_alone(monkeypatch):
    seen = []
    task = SimpleNamespace(main=lambda: seen.append(sys.argv[1:]))
    monkeypatch.setitem(sys.modules, "a_job.a_task", task)
    monkeypatch.setattr("sys.argv", ["run_task.py", "a_job.a_task", "--dataset", "plants_batches"])
    run_task.main()
    assert seen == [["--dataset", "plants_batches"]]
