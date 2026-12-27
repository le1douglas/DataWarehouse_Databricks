# CLAUDE.md
A bronze/silver/gold data warehouse on Databricks (Free Edition), with dbt v2 and NiceGUI web apps. Bad data never reaches silver: a load that fails its data tests is refused whole, and the data is fixed where it came from. Gold is where the data modeling happens.

This file holds only what the code does not show: rules, permissions and traps. How something works is in the code and in the docs listed at the end.

## How to work
- One step at a time: make the change that was asked, report, and wait. Large multi-file changes in one go are not wanted.
- Adding a dataset runs by phase: a go covers a phase's steps, up to its gate (`docs/datasets/ADDING_A_DATASET.md`).
- Files outside the repo are read only. Ask permission when one needs to change. The env file (`docker/.env`) holds the Databricks secret: never edit or print it. Its template is `docker/.env.example`: a variable added to the compose goes there too.
- What is unfinished or parked is in `docs/REMINDERS.md`.

## Permissions
- On `dev` or a `feature-*` or `hotfix-*` branch, in a dev container, any command that affects the `dev` catalog is allowed.
- `prod` is not touched in any way, and neither is its bundle: they are the owner's, deployed by GitHub from a release's tag once the owner approves.

## Environment
- Claude Code usually runs inside the dev container, already signed in to Databricks as dev's service principal. There is no Docker inside: commands that need Docker, such as an image build (`docker/setup_dev.cmd`), are for the user to run on Windows.
- Only when working from Windows: in Bash, a container path (`--workdir /usr/app`) needs `MSYS_NO_PATHCONV=1` in front of the docker command.
- The old Postgres repo runs on the same machine, with its own compose project (`dw-dev`), images (`webapps:dev`, `dev:dev`) and port (8080): not this repo's.
- A library is never installed by hand (`pip install`, `uv pip install`): it goes into its `docker/pipeline/requirements-<venv>.in`, or `python/pyproject.toml` for the web apps. Then compile the lock (the command in the `.txt`'s header, from the repo root, or `uv lock` in `python/`), have the images built, and commit both files.
- A dbt package added to `packages.yml` needs `package-lock.yml` updated too, then the dev image built.
- SQL checks: `dbt show --inline` (`--limit`, not a `limit` in the query), or `databricks api post /api/2.0/sql/statements`. Every query wakes the SQL warehouse: mind Free Edition's quota.

## Databricks and dbt
- Look a Databricks or dbt v2 behavior up in their docs before relying on it, and probe it in `dev` only where the docs say nothing. Databricks differs from Postgres in places that cost a load before: a bare `decimal` is `decimal(10,0)`, `any_value` keeps nulls, a view does not keep its `order by`, a time without seconds does not cast, a file whose name starts with `_` or `.` reads as empty.
- Use `dbt build`, not `dbt run`: it runs the tests. A build outside the jobs is unsupported, and the code doesn't guard against one: by hand, only `dbt show`, `dbt parse` or `dbt compile`.
- A job runs the deployed copy of its code and of the dbt project, never the working copy. After a change to either, from `databricks/`: `databricks bundle deploy -t dev`, then `databricks bundle run -t dev <job>`.
- After a seed or a model changes: deploy, run `setup_warehouse`, then run the web apps again (`databricks bundle run -t dev webapps`, and the local server). They read their checks as they start, and check with the old ones until then.
- Run `setup_warehouse` and `reset_database` one at a time, and start no load meanwhile: their guard does not see a load started after it.
- The altimate-code plugin gives dbt lineage, impact analysis and a check after each model edit. Never use `/altimate-code:altimate`, which delegates to Altimate's agent, and `/altimate-code:review` only with `--no-ai`. Run `dbt compile --write-catalog` before its lineage or impact tools or its review: without it they miss column lineage, and the review does not check column references.

## Data rules
- Every day in silver and gold is `local_date`, the day as the source wrote it, never a timestamp's day, which is UTC's. Gold's today is Amsterdam's, not `current_date()`, which is UTC's too.
- Empty string means null, and so does `n.a`, a value the source did not take. Both are null from staging on. Why a value is null is a column, such as `reading_status`, never a marker value.
- `reading_status` is the first column of every dataset a web app writes, and only of those. A draft's row is `in_progress` until it is done, and Submit sends none: staging accepts only the dataset's done values, such as `measured` and `skipped`. A skipped row was skipped on purpose and reaches gold.

## Web apps
- Decided by the owner: a draft stays editable while its load runs, and the web apps never read a load. One that is not published is the engineer's to spot in `load_dataset`'s runs, and the user is not told.
- Read NiceGUI's own guide before changing the interface: `/opt/venvs/webapps/lib/python3.14/site-packages/nicegui/llms.md` in the dev container, the installed version's, or https://nicegui.io/llms.txt. The full documentation is one JSON file, https://nicegui.io/static/sitewide_index.json: look an API up there, do not guess it.

## Architecture diagram
- `docs/diagrams/workspace.dsl` is the C4 model of the system: its people, systems and containers, no components. The owner arranges its boxes by hand at `http://localhost:18081`, which writes their places to `docs/diagrams/workspace.json`. Never edit that file, and add no `autoLayout` to a view: say which new boxes are to be placed.
- It changes with the code: a change that adds, removes or renames a job, an app, a database, a schema or an outside system, or a connection between them, updates `workspace.dsl` in the same change, without being asked. A new dataset, model, task or page does not.
- After each edit, check it with the MCP server `structurizr`: `validate`, reading its answer, as an error may come back as a normal result, then `inspect`. If the server does not answer, say so: it is the user's to start, on Windows.

## Docs
- `docs/CODING_STANDARDS.md`: the naming conventions, the programming style, and how the dbt project, the jobs, the web apps and their drafts are built.
- `docs/GIT_STANDARDS.md`: the branches, the actions that move changes between them, and the guardrails.
- `docs/GLOSSARY.md`: the domain modeling names. They live only there, never in a root `GLOSSARY.md`.
- `databricks/README.md`: the setup of an environment, its deploys and its readers.
- `docs/datasets/ADDING_A_DATASET.md`: the engineer's guide to a new dataset or source, and `docs/datasets/ADDING_A_DATASET_FORM.md` the form the domain expert and the engineer fill in together. Follow the guide, and correct it where it turns out wrong. Neither names a real dataset.
- `docs/datasets/<DATASET>.md`: a dataset's spec and decisions, a copy of the form with the engineer's part below it, not in `.scratch/`.
- `.scratch/<feature-slug>/`: issues and specs, as markdown files.
