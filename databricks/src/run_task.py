# databricks puts only a script's own folder on the import path: every python task starts here, so it can import _shared
#   run_task.py load_dataset.ingest.ingest <the task's arguments>
import sys
from importlib import import_module


def main() -> None:
    # taken out, so the task's argparse sees only its own arguments
    task = sys.argv.pop(1)
    import_module(task).main()


if __name__ == "__main__":
    main()
