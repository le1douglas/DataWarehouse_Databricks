# Coding standards

How code in this repository is named and written. Domain terms are defined in `docs/GLOSSARY.md`; formatting is done by `dbt format` and `dbt lint` (config in `data_build_tool/.sqlfluff`, SQLFluff's format) and `ruff` (config in `pyproject.toml`) and is not repeated here.

## Which rules win

- In `python/src`, the web apps, `docs/NICEGUI_STANDARDS.md` is NiceGUI's own standard and is followed as it is: where it and this file disagree, it wins (`logging`, not `print()`). This file adds only what NiceGUI leaves open: names, comments, queries.
- Everywhere else this file holds. `docs/NICEGUI_STANDARDS.md` is not edited to fit the project.

## Comments

- A comment exists only when it holds crucial information that cannot easily be gathered otherwise: from the code, its names, or the docs. Never one just because.
- What the code does is rarely that: the names say it. Why usually is, when the reason has an unexpected consequence, works around a platform quirk, or is a choice that is not industry standard (`-- a view does not keep its order by`). So can be what a parameter must hold when its type does not say it (`allow_overwrite`: `true` or `false` as text), a short what on a UI element (`# the card's Delete button`), or a pointer to another file the code must change with.
- The test is usefulness, not a list of bans: a docstring, a file header or a pointer that only documents for documentation's sake goes.
- Short, plain, lowercase, above the code it explains. This holds for Python, SQL, Jinja, YAML, the DDL and the Docker and setup files alike.

## Naming

- One name per dataset (`journal_entries`, `JournalEntries` in class names), spelled the same everywhere. The shape is `<layer prefix>_<dataset>__<detail>`: the step goes before the dataset, a detail of it (a test rule) after it.
- Schemas are `<environment>_<layer>`, with the full layer word: `dev_bronze` in the catalog `dev`, `prod_bronze` in `prod`. The prefix is the bundle's `name_prefix`, and dbt's default from the target's `schema`; the hand-written DDL takes it as a parameter. No code writes a schema's full name. The docs name a schema by its layer alone. Everything inside a schema, and everything that refers to it, uses the layer's prefix:

  | Schema | Prefix |
  |---|---|
  | `bronze` | `brnz_` for the raw tables, `stg_` for the staging views |
  | `silver` | `slvr_` for the datasets, `ref_` for the reference data |
  | `seeds` | `seed_` |
  | `gold` | `dim_` for the dimensions, `fct_` for the facts |
  | `control` | `ctl_`, the table only the job `load_dataset` writes and the views of what failed in each load |

- A prefix never contains an underscore: the prefix ends at the first `_`, the detail starts at `__`. Prefixes do not need the same length.
- Tables and dbt models: `<prefix>_<dataset>` (`bronze.brnz_journal_entries`, `slvr_journal_entries`). The dbt file name is the relation name; no `alias` and no `generate_alias_name` or `generate_schema_name` override. The folder decides materialisation and schema in `dbt_project.yml`.
- dbt sources are named after the layer, without the schema's prefix, and the table: `source("bronze", "brnz_journal_entries")`.
- Every data test of a dataset lives in `models/staging/stg_<dataset>.yml`, next to its columns and types: the tests of its rows and of the file (shape, row count) alike, since staging holds the one load under audit. Use dbt_expectations, dbt_utils and Elementary's `_with_context` tests, and ours in `tests/generic/`. A rule about rows is a test that returns them whole, `row_id` included: a draft's check at Submit places a failure on the row its `row_id` names, in the columns the test names (its column, and any argument that is a staging column), and a test that returns no `row_id`, such as a row count, fails the draft as a whole. A rule written otherwise still works, its message on the draft, which is the hint to change it. A test must compile on an `ephemeral` staging, as the check compiles it: it never reads the model's columns from its relation (`adapter.get_columns_in_relation`, `dbt_utils.star`), which is why `row_id` takes our `unique_with_context` and not Elementary's, and `hypothetical_silver_after_this_load` reads the columns from staging's yml in dbt's graph. Elementary's models are disabled: it is installed for its tests, and stores nothing. Severity `error` is the default, set for every data test in `dbt_project.yml`. A data test that only informs and must not refuse the upload, such as `warn_overwritten_rows`, sets `severity: warn` in its own config, with a comment that says why.
- Every data test sets `config.meta.description`, the message the user sees: it says what must be true of the value, and the value itself comes from the delivery. A web app's user reads it on a draft at Submit, an engineer in a file's load log, so a dataset a web app writes names neither: `another journal entry has the same local_date and absolute_position`, not `in this file`.
- What failed in a load is in its run's task logs, `audit`'s and `publish`'s, which name each failing test and how many rows it returned; why `ingest` refused a delivery is in `ingest`'s. Nothing of it is stored: a refused load of a walk is a bug, as the walk passed its check at Submit, and a refused file is the engineer's, read from the log.
- A load's current state is read from `ctl_loads__current`, a view in `models/control/`: one row per load, its latest row in `ctl_loads`. The job `load_dataset`'s queries read it, so the latest-row logic is written once.
- The columns and types of a dataset are declared only in `models/staging/stg_<dataset>.yml`, every column with its `data_type`, next to its data tests. A type is Databricks': `string`, not `varchar(50)`; a decimal is `decimal(10,2)`, never a bare `decimal` or `numeric`, which is `decimal(10,0)`, whole numbers. 2 decimals, what gold shows: a dataset that needs more revisits it. A limit is a rule like any other: a data test in staging that reports the row, such as the regex `^.{0,50}$` on `strain`, a column test so the failure names its field. Gold may present sized types. Staging and gold enforce their contract for the whole folder in `dbt_project.yml`, so a model there fails to build until every column is declared with its type; silver has none. `stg_<dataset>.sql` is a hand-written CTE, the only per-source code, then `{{ cast_select("<cte>") }}`, which reads the model's own yml and casts every column except `row_id`: a value that cannot be cast becomes null and fails `not_null`. `stg_<dataset>.sql` starts with `{{ select_staging_input(source("bronze", "brnz_<dataset>")) }}`, its first select: the load the job names (`--vars '{load_id: <run id>}'`), or a web app's draft at Submit (the var `draft`), and nothing without either. `slvr_<dataset>.sql` is `select * from {{ ref("stg_<dataset>") }}`, staging's rows unchanged: silver takes its types from staging, and `on_schema_change: fail` stops the build when they change. `slvr_<dataset>.yml` is documentation, every column with its description, as in gold's, and no types, plus one setting: `unique_key`, the business key, the only place it is declared. `unique_business_key_in_load_and_silver` (which takes no columns), and `warn_overwritten_rows` read it from there. Any other set of columns that must be unique together is a `unique_columns_in_load_and_silver` test in the staging yml, with its columns written there; the business-key test is a wrapper of it. Date ranges that must not overlap within a column's value (one plants batch per room at a time) are a `non_overlapping_dates_in_load_and_silver` test (`partition_by`, `start_column`, `end_column`), both ends included. Both judge the load against `hypothetical_silver_after_this_load` (`macros/`), what silver would hold if the load were published: the load, and silver's rows it does not replace by `unique_key`, every column listed by name (`dbt_utils.star`), as Databricks documents no union by name. Data tests are used instead of constraints: silver has none, and no index, as Databricks has none (D11). Nothing writes to the dbt layers outside `dbt build` (the jobs' own code writes only bronze and `control`), so a constraint would only repeat a test.
- Python: one class per file, file in snake case, class in PascalCase. Test files are `test_<module>.py`, with a name that is unique across `python/tests/`.
- Seeds: `seeds/seed_<name>.csv`, with a yml next to it, `seed_<name>.yml`, that declares every column's type (`column_types`), the types gold has, so no `ref_` casts and a changed value cannot change a type; its description and data tests are on its `ref_`, never on the seed. A csv is named after what it holds (`seed_relative_position_values`). The reference data is one view per seed or combination of seeds in `models/ref/`, `ref_<name>` in `silver`: it selects from the seeds (`ref_rooms`) or combines their rows (`ref_absolute_positions`), and its yml holds every data test of the reference data, written once. A part of a `ref_` is not a view of its own: a test against only some of its rows uses `relationships_where_with_context` (`tests/generic/`) with a `to_condition`, such as a plants batch's room against `ref_rooms` where `assigned_stage = 'flowering'`. Staging and silver test against the `ref_` models, gold publishes them: each `dim_<name>` is a table that selects from its `ref_`, with a contract (names and types), descriptions and its primary key, and no other data tests. Gold is the only layer the readers use, so a `dim_` exists even when it equals its `ref_`; it is free to reshape it, and staging and silver never depend on gold. A fact's key, nulls and ranges are guarded by the staging tests of its dataset; in gold its primary key is its business key, and its foreign keys point at the dimensions. Silver has no foreign key to a `ref_`: a view has no constraints, and recreating a table drops every foreign key pointing at it with `CASCADE`, and an incremental silver never creates its constraints again. Instead the `relationships` test is on staging and judges the load: a load is judged once, so a row removed from a seed later does not fail rows already in silver. Gold judges it again: each foreign key, and each column that names a dimension without one (`dim_plants_batches.room`, a dimension points at no other), has an `elementary.relationships_with_context` test to its `dim_`. A seed row removed while silver still names it fails `setup_warehouse`'s build, and every later `publish` that rebuilds the gold model naming it: the model is rebuilt with the orphan, its test fails, and the models after it are skipped and keep their previous rows. That load ends `failed` with its rows already in silver, until the seed gets the row back or the rows naming it are replaced. Gold's joins to the dims stay left joins, so the test reports the orphan instead of a join dropping its row. The gate into silver is the job running `publish` only after the audit passed, not dbt skipping a model after a failed test, so silver needs no `-- depends_on` on the `ref_` models. After a seed change, deploy the bundle and run the job `setup_warehouse` (the seeds and every model, without the data tests of a load), never while a load runs: it rebuilds gold from silver, so every dim and fact takes the change at once. The setup build drops and creates every seed (`+full_refresh: true` in `dbt_project.yml`), so a changed type needs nothing more.
- Constraints: the hand-written DDL declares none, as Databricks enforces no key. A gold model's keys are `constraints:` in its yml, on its contract: `primary_key` and `foreign_key` (`to: ref("dim_<name>")`, `to_columns`) at the model's level, named `<table>_pk` and `<table>_<column>_fk`, and `not_null` on each primary key column. Databricks records the keys in Unity Catalog without enforcing them, so the readers (Excel, Power BI, Catalog Explorer's diagram) see them, and nothing in the pipeline relies on them: staging's tests and the `ref_` tests keep its primary keys true, and a `relationships` test on each foreign key (above) keeps its foreign keys true: gold's only data tests, as they judge what can change after a load, the seeds. Every other rule is tested before gold. A gold model must not repeat a row: each of its joins matches at most one row, on a key unique before gold or on a condition a staging or `ref_` test keeps to one match. That is the model's code, checked when it is written, not by a data test. Each build of a table declares its keys again. Recreating a table drops, without a word, every foreign key pointing at it; dbt counts a foreign key's `to:` as a dependency, so any build of `<model>+` rebuilds the tables that hold them and declares them again. A table whose build fails keeps its old rows, without the foreign keys a rebuilt parent dropped, until its next build. The primary key of a `dim_` is its natural key, of a `fct_` its business key. `row_id` is unique, but not declared: dbt declares no `unique` constraint on Databricks. Each staging model tests it within the load (`unique_with_context`, `tests/generic/`): ingest gives it, so a duplicate is the pipeline's bug, never the file's. dbt cannot declare a test for every model in `dbt_project.yml`, so each staging yml has its own. Silver has no constraints.
- Readers of gold: every reader outside dbt (an app, an Excel sheet) is an exposure in `models/exposures.yml`, `depends_on` each model it reads, with `owner: {name: dw}` and its file in `analytics/` as `config.meta.file`. That is the data contract between the warehouse and the reader: a reader that starts reading a model adds it in the same change, and `dbt ls --select +exposure:<name>` lists what a change to the warehouse can break.

## SQL style

- dbt models: small CTEs joined back together, not a chain where each CTE carries every column forward with `select *`:
  - First, one import CTE per `ref()`, named after the model it reads (`journal_entries`, `plants_batches`).
  - Then CTEs named with a verb (`assign_room`, `assign_dates`), each doing one thing. Each one returns `row_id` and only the columns it adds. It can build on another one, as `assign_plants_batch` reads `assign_room`.
  - The final select starts from the import CTE, left joins each of these CTEs on `row_id`, so no row is dropped, and lists its columns explicitly, so helper columns are not exposed. Every column there has an `as`, even when the name does not change (`assign_load.dataset as dataset`), so the output's names read in one column. Inside a CTE `as` is optional. The linter's `aliasing.self_alias.column` is off for this (`data_build_tool/.sqlfluff`).
  - Each of these CTEs must return at most one row per `row_id`, or the join repeats the row.
- Do not repeat logic across CTEs: compute a value once and reuse it.
- Before writing SQL or Jinja for a common pattern (pivot, unpivot, date spine, surrogate key, union of relations, deduplication, a column list from a relation), check the installed packages (`packages.yml`) for a macro that does it, dbt_utils first, and use it. Write it by hand only when no macro fits, and say why in a comment (such as `pivot` writing its own alias, so nothing can wrap it). Example: `fct_journal_entries__daily` pivots with `dbt_utils.pivot`. The same holds for data tests (dbt_expectations, dbt_utils, Elementary, above) before a test in `tests/generic/`.
- Repeated column lists go in a Jinja `{% set %}` list and a loop.
- Hand-written DDL (`databricks/src/setup_warehouse/create_tables/create_tables.sql`): uppercase keywords, `CREATE TABLE IF NOT EXISTS`, never `CREATE OR REPLACE` (append-only tables refuse it). It is not formatted by any tool.
- A bronze table declares the load metadata columns first (`docs/GLOSSARY.md`), then only the columns the source sends, every one `STRING`, with `TBLPROPERTIES ('delta.appendOnly' = 'true')`. Databricks has no table inheritance and enforces no key. The list of the load metadata columns is declared three times, once per language, each naming the other two: bronze's DDL, `LOAD_METADATA_COLUMNS` in `databricks/src/load_dataset/ingest/s1_check_request/check_request.py` and the `load_metadata_columns` var in `data_build_tool/dbt_project.yml`.
- `dbt format` (layout) and `dbt lint` (every rule, reported) are the only SQL tools, run from `data_build_tool/`: do not add another formatter next to them. They read `data_build_tool/.sqlfluff`, SQLFluff's format and rule codes, as SQLFluff does not run on dbt v2 (D21). A cast is `::`, not `cast()`; `group by` and `order by` name their columns, never a number. The hand-written DDL is not formatted by any tool.


## Python style

- Database errors are caught per exception type, printed with context, and re-raised.
- A function used only inside its module starts with `_`.
- A function is named with a verb, where one fits: `get_bronze_column_names`, `read_query`, `draw_walk_page`.
- A job's query is a `.sql` file of its own in a `sql/` folder next to the module that runs it, read once at import with `read_query` (`databricks/src/_shared/sql_text.py`). Values are bound to named markers, `:name`, never pasted into the text; a table is `identifier(:schema_prefix || '_bronze.…')`. Only what SQL cannot bind is a `{name}` the code fills, such as the column list of `insert_bronze.sql`, taken from bronze's own columns. No tool lints them: `dbt lint` reads only the dbt project. A web app's few queries, short ones, are a constant in the module that runs them, bound the same way (`_shared/core/warehouse/rooms/rooms.py`).

## The Databricks jobs

Everything the bundle deploys is in `databricks/`:

```
databricks/
    databricks.yml                  the targets and the variables, the jobs' package versions included
    resources/<job>.job.yml         a job: its tasks, their order, parameters, retries and packages
              warehouse.*.yml       the schemas and the volumes
              webapps.*.yml         the web apps' app and database
    src/run_task.py                 starts every python task, by its module's name
        <job>/<task>/<task>.py      what a task runs, or <task>.sql
                     sql/           the queries its python runs
                     s1_<step>/     a step of a big python task: <step>.py, and its queries in sql/
                     _shared/       what the task's steps share
              _shared/              what the job's tasks share
        _shared/                    what the jobs share: modules, and whole tasks, <task>/<task>.py
    tests/<job>/test_<module>.py    the unit tests, _shared/ alike
```

- `src/` has three levels, the same in every job: job, task, step. Only `run_task.py` is directly in `src/`, and no file is directly in a job's folder.
- **A job** has one name, its `.job.yml`, its key there and its folder in `src/`: `load_dataset`. Everything only that job runs is in its folder, Python and SQL alike.
- **A task** always has a folder, even for one file, named after its `task_key`, a verb: `record_outcome/`. The file it runs has the same name, `record_outcome.sql`, and is the only `.sql` directly in it: a query a Python task runs is in `sql/`. A task more than one job runs has its folder in `src/_shared/`: `refuse_during_load/`.
- **A step** is optional, for a Python task too big for one file: `ingest.py` calls its steps in order, all in the one task, and each has a folder next to it, numbered in that order, `s1_check_request/` to `s5_record_state/` (an `s` first, as a Python name cannot start with a digit). A step's module and function have its name without the number, `check_request`. A step never calls another: what one gives the next goes through `ingest.py`.
- **What is shared** is in the `_shared/` of the lowest level that covers all who use it: a task's for its steps, a job's for its tasks, `src/_shared/` for the jobs. It is written once, and a change to it is tested in all that import it.
- The `.job.yml` holds no logic, only what is around a task. A task without code of its own has no folder: a dbt task, as Databricks takes its commands from the yml only and its code is the dbt project, and a Run Job task. So the yml, not the folders, lists all of a job's tasks.
- A Python task is a module with a `main()` that reads its arguments. Its `python_file` is always `src/run_task.py`, its first parameter the module, `load_dataset.ingest.ingest`: Databricks puts only the script's own folder on the import path, so a script inside a job's folder could not import `_shared/`.
- A module is imported by its full name, `from _shared.schema_prefix import SchemaPrefix`. A job imports from `src/_shared/` and its own folder, never another job's, and a task never from another task's. A module imports only the packages its tasks install: `ingest` has Spark and nothing else, so nothing it imports may need `psycopg`.
- A job that ends with what another job does runs that job, with a Run Job task (`run_job_task`, the job's id as `${resources.jobs.<job>.id}`), never a copy of its tasks: `reset_database` ends with `run_setup_warehouse`. A job of one target only is declared under that target in its `.job.yml`.
- A notebook is a `.py` file with `# Databricks notebook source` as its first line, never an `.ipynb`: it reads in a diff and ruff checks it.
- The tests run in the jobs' own venv: `/opt/venvs/databricks/bin/python -m pytest databricks/tests`. A test file's name is used once across the folders. Directly in `tests/` are the tests of the repo's rules, of no job: `test_versions.py` (the versions that move together) and `test_dbt_project_rules.py` (this document's rules about the dbt project that dbt does not check: gold's keys, a dataset's parts, which layer reads which, the readers' exposures).

## Web apps

The NiceGUI web apps in `python/src`, the data collection programs, one server for all of them:

```
python/src/
    _shared/              what more than one web app uses
        main.py           the server: every web app's web_app.py imported, ui.run
        settings.py       what every web app shares: TIMEZONE, VERSION, CATALOG, SQL_WAREHOUSE_ID,
                          DATABASE_ENDPOINT, DATABRICKS_APP_PORT
        core/             the shared behaviour: the clock (clock.py), the web apps found by their folders and what
                          each declares (web_apps.py, WebApp), the one client of Databricks (databricks_api.py), the
                          draft (draft.py, Draft, and its row, draft_row.py), a draft's load started and the day of
                          its Submit saved (submission.py), what the warehouse decides, as the web apps get it
                          (warehouse/: the rooms a draft is made with, rooms/rooms.py; its rules for a draft,
                          draft_check/: the tests read from the volume, compiled_draft_tests.py, the check run,
                          draft_check.py, its failures, failures_feedback_*.py, and their status, failure_status.py),
                          the web apps' own database (lakebase/: lakebase_connection.py, the one place a statement is sent from;
                          draft_rows.py, the drafts' tables and what is kept of each draft; persistent_setting.py, a
                          setting a person changes while the app runs, PersistentSetting, declared in a web app's
                          settings.py with its default)
        pages/home/       the page at /: every web app, a link to its start under its title
        ui/               the shared elements: status bar (title, Back), page layout, confirm dialog, then two
                          folders: draft_grid/, a draft edited in place with its check's failures on its cells (the
                          grid, the failure tooltip and the failures' colors), and submit/, Submit (the submit page that
                          puts the grid and Submit together, submit_page.py; the submit flow, its submit dialog and the
                          draft report box)
    <web app>/            one per web app, named after it, such as journal_entries
        web_app.py        its pages imported, WEB_APP: its title and its start
        page_urls.py      every url of the app, once: the patterns of @ui.page and the functions that fill them
        settings.py       its own settings, its TITLE included. no NiceGUI: core/ reads it
        core/             its behaviour: its row class and draft class at least
        pages/<page>/     one folder per page: <page>_page.py, its route, and ui/, the elements only it uses
```

- A new web app: a folder with `web_app.py` (`WEB_APP`), `page_urls.py`, `settings.py` (`TITLE`), a row class and a draft class in `core/`, its drafts' tables (`create_webapps_tables.sql`), and a page that calls `draw_submit_page` (`_shared/ui/submit/submit_page.py`) with what differs: its title, where Back goes, what a cell takes. The grid, Submit, the check of the draft and its failures, the load and the status bar come with it.
- What differs per dataset is an argument of the shared code (a page's, the grid's `read_cell_input`), not a subclass that overrides a method; a dataset subclasses only the draft's row and the draft.
- The clock is read only through `_shared/core/clock.py` (`now`, `today`), urls only through the app's `page_urls.py`, Databricks only through `databricks_api.py`.
- A draft's columns are its row class's fields, one per column of the bronze table, in its order, then `record_index`, the draft's table's key (each row's place in the draft, 0 for the first): declared once in Python, checked by the load's ingest against bronze's columns. `record_index` is no row's field and no column of bronze, so the grid does not show it; staging reads it as a draft row's `row_id` when it checks the draft, so each failing row the check returns names it, and the grid finds the row by it, its grid row id.
- Reference data is read from the warehouse, with a query on the SQL warehouse (`databricks_api.query`), once per process, started in the background as the server starts and kept, such as the rooms (`_shared/core/warehouse/rooms/rooms.py`): never a copy of a seed kept by hand. The checks of a draft the same way, from what `setup_warehouse` compiled into the volume `control.webapps_tests` (`_shared/core/warehouse/draft_check/compiled_draft_tests.py`): the web apps hold no rule of their own, and name no test but `warn_overwritten_rows`, whose rows are Submit's question.
- Everything of one web app lives in its folder, and `_shared/` names no web app. A new web app is a new folder with its `web_app.py`, which `_shared/core/web_apps.py` finds: nothing in `_shared/` changes, and `/` lists it.
- Every route of a web app is under `/<web app>`, its folder's name: its start at `/<web app>`, the rest below it (`/journal_entries/<walk>`). `/` is `_shared`'s.
- A web app imports from `_shared/` and from its own folder, never from another web app.
- Code moves to `_shared/` once a second web app uses it, not ahead of time: the pens stay in `journal_entries/` until another web app takes one.
- `_` only on `_shared/`, so it sorts above the web apps. The names inside it have none.
- In every `core/`, the behaviour, without NiceGUI (ruff's `TID251`, `pyproject.toml`); how it is shown in `pages/` and `ui/`.
- Imports are from `python/src`, on `PYTHONPATH` in every image: `from _shared.core.warehouse import load_dataset`, `from journal_entries.core.walk.walk import Walk`.
- No `__init__.py`: a folder imports as a package without one. The exception is `python/tests`, where two test files of the same name need one each.

## Drafts and the web apps' database

A web app's draft is what its user sees and works on, such as journal entries' walk: its rows, in a table of its own in the web apps' database, Lakebase's Postgres, a project per environment (D42). Its load reads the table itself, through Unity Catalog. A file to load by hand lives in its dataset's landing volume, `/Volumes/<catalog>/<catalog>_landing/<dataset>/` (D8), put there through the Databricks UI or `databricks fs cp`; the web apps write none. There is no local folder of files to load.

```
the web apps' database (Lakebase, a project per environment: webapps-dev, webapps-prod)
    webapps.settings                   the persistent settings that were set
    webapps.drafts_metadata            what is kept of each draft besides its rows: the day of its last Submit
    <dataset>.<draft>                  a draft's rows, such as journal_entries.morning, grosens_readings.grosens:
                                       record_index (the key), then bronze's columns, every one text
the same database in Unity Catalog (webapps_<catalog>, read-only, registered by the owner)
    <dataset>.<draft>                  what a check reads at Submit (the parameter :draft), and what a load reads:
                                       load_dataset with source=lakebase, source_name=<draft>
the web apps' checks (/Volumes/<catalog>/<catalog>_control/webapps_tests, written by setup_warehouse)
    target/manifest.json               every data test of staging, compiled for a draft
    info_schema/                       dbt's column lineage of staging
landing volume (/Volumes/<catalog>/<catalog>_landing)
    <dataset>/<any name>.csv           a file put there by hand: load_dataset with source=file, source_name=<file>
```

- The web apps read and write their drafts' rows in Postgres, and start and follow their loads through the Jobs API. The job gets a dataset and a draft's name, and reads the rows through Unity Catalog: never through the app.
- The sign-in: the Databricks App's is a service principal of its own, which Databricks puts in its environment; the local server's is the pipeline's, `DATABRICKS_*` in the env file.
- The tables are made by the job `setup_warehouse` (`databricks/src/setup_warehouse/create_webapps_tables/sql/create_webapps_tables.sql`), whose service principal owns them. The app only reads and writes rows; a server makes no table. A new walk is a new table there, with its grant.
- The database is never read on a timer or in a binding (`lakebase_connection.py`): that would hold the page at each read, and keep the database from going to sleep. What such a place needs is kept in memory.
- A save writes its own row, by its key (`draft_rows.py`). Making the draft new and making it ready for Submit write every row in one transaction.
- Submit asks, every time, whether the rows may replace what was already submitted (Cancel, Don't overwrite, Overwrite): only the warehouse knows what was sent, by whom or by hand. The answer is the load's `allow_overwrite`. Then the rows are made ready and `load_dataset` started with `{dataset, source: lakebase, source_name: <walk>, allow_overwrite}`.
- Nothing deletes a draft's rows after Submit: they are what bronze got. A draft is made new only as its page opens (`Draft.open`), when it has no rows or its last Submit was before today: a read or a write never makes it, and one that finds no rows, such as on a page left open across a reset, raises `DraftEmptiedError`, said in the page; one never sent goes on. If Postgres loses its rows, the draft starts new: what was sent is in bronze and silver.
- A draft's state is read from its rows and the day of its last Submit, which Submit saves in `webapps.drafts_metadata` once the load has started (a row per draft, `last_submitted_on`, `submission.py`). Starting the walk again deletes the day in the same transaction as the new rows, so new rows never meet an old Submit. The web apps never read a load: the user's part ends when the check passes and the load has started, and a load that is not published is the engineer's, seen in `load_dataset`'s runs.
- The pipeline never moves or deletes a file of the landing volume, loaded or refused. Bronze and `ctl_loads.content_hash` keep every load.
- **One tab per draft.** Two tabs on different rows of a draft keep both their values: a write changes its own row only. On the same row the last one stays, and no tab shows the other's values until it is loaded again. A draft stays editable while its load runs, in any tab (owner, 2026-12-23): an edit before `ingest` reads the table goes into the load unchecked by Submit, and the load's own tests judge it; one after it is in the rows but not in bronze, until the next Submit. Keep a draft open in one tab.
