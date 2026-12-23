# Coding standards

How code in this repository is named and written. Domain terms are defined in `docs/GLOSSARY.md`; formatting is done by `dbt format` and `dbt lint` (config in `data_build_tool/.sqlfluff`, SQLFluff's format) and `ruff` (config in `pyproject.toml`) and is not repeated here.

## Which rules win

- In `python/src`, the web apps, `docs/NICEGUI_STANDARDS.md` is NiceGUI's own standard and is followed as it is: where it and this file disagree, it wins (`logging`, not `print()`). This file adds only what NiceGUI leaves open: names, comments, queries.
- Everywhere else this file holds. `docs/NICEGUI_STANDARDS.md` is not edited to fit the project.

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
- Every data test of a dataset lives in `models/staging/stg_<dataset>.yml`, next to its columns and types: the tests of its rows and of the file (shape, row count) alike, since staging holds the one load under audit. Use dbt_expectations, dbt_utils and Elementary's `_with_context` tests, which return whole rows: Elementary stores what a test selects. Severity `error` is the default, set for every data test in `dbt_project.yml`. A data test that only informs and must not refuse the upload, such as `warn_overwritten_rows`, sets `severity: warn` in its own config, with a comment that says why.
- Every data test sets `config.meta.description`, the message the user sees: it says what must be true of the value, and the value itself comes from the file.
- What failed or warned in a load is read from three views in `control`, built in `models/control/`. The first two are built on Elementary's tables and `ctl_loads__current`, and a test run goes to one or the other by what Elementary stored for it, not by the test's name or by how many rows it compares (the duplicates of a uniqueness test name their rows):
  - `ctl_failures__rows`: the runs whose stored rows carry a `row_id`, one row per failing row, named by its `row_id` (bronze does not number the file's rows: a row's place is the source's to give), the field, the value staging judged (`failing_value`), the text the file sent (`source_value`, from bronze) both whole rows (json objects as text), and everything the test run returned (`test_output_raw`, a json array as text, the same on each of the run's rows). `collect_source_rows` has one select per bronze table, each `brnz_` relation of `bronze` (`dbt_utils.get_relations_by_pattern`), read when the model is compiled: a new dataset needs nothing there, but the bronze tables are not in the model's lineage. By design, every `brnz_` relation of `bronze` is a dataset's bronze table, with the load metadata columns (`row_id`, `load_id`, the `load_metadata_columns` var) that every load writes: one without them, such as a scratch copy, breaks the view for every load, so scratch tables go in another schema, such as `default`.
  - `ctl_failures__load`: every other run that did not pass, one row each, the load judged as a whole: a file failure (the row count), an error (`error_message`) or a skip, with what the test returned (`test_output_raw`).
  - `ctl_failures__ingest`: one row per file `ingest` refused before it reached bronze, so before any test (a bad name, no file, a duplicate, a row with the wrong number of fields, a header that does not match bronze), with the reason ingest wrote in `ctl_loads.state_description`. It reads only `ctl_loads`, the rows in state `refused_at_ingest`, a load's only row.
  - `ctl_failures`, ephemeral, holds the columns `__rows` and `__load` share. A run belongs to a load through the `load_id` var, so a setup build or a hand run is in neither view.
- A load's current state is read from `ctl_loads__current`, a view in `models/control/`: one row per load, its latest row in `ctl_loads`. The job `load_dataset`'s queries and `ctl_failures` read it, so the latest-row logic is written once; only `ctl_failures__ingest`, whose rows are a load's only row, reads `ctl_loads` itself.
- The columns and types of a dataset are declared only in `models/staging/stg_<dataset>.yml`, every column with its `data_type`, next to its data tests. A type is Databricks': `string`, not `varchar(50)`; a decimal is `decimal(10,2)`, never a bare `decimal` or `numeric`, which is `decimal(10,0)`, whole numbers. 2 decimals, what gold shows: a dataset that needs more revisits it. A limit is a rule like any other: a data test in staging that reports the row, such as the regex `^.{0,50}$` on `strain`, a column test so the failure names its field. Gold may present sized types. Staging and gold enforce their contract for the whole folder in `dbt_project.yml`, so a model there fails to build until every column is declared with its type; silver has none. `stg_<dataset>.sql` is a hand-written CTE, the only per-source code, then `{{ cast_select("<cte>") }}`, which reads the model's own yml and casts every column except `row_id`: a value that cannot be cast becomes null and fails `not_null`. `stg_<dataset>.sql` selects only the load the job names, `where {{ is_selected_load() }}` (`--vars '{load_id: <uuid>}'`), and nothing without it. `slvr_<dataset>.sql` is `select * from {{ ref("stg_<dataset>") }}`, staging's rows unchanged: silver takes its types from staging, and `on_schema_change: fail` stops the build when they change. `slvr_<dataset>.yml` is documentation, descriptions with no types, plus one setting: `unique_key`, the business key, the only place it is declared. `unique_business_key_in_load_and_silver` (which takes no columns), and `warn_overwritten_rows` read it from there. Any other set of columns that must be unique together is a `unique_columns_in_load_and_silver` test in the staging yml, with its columns written there; the business-key test is a wrapper of it. Date ranges that must not overlap within a column's value (one plants batch per room at a time) are a `non_overlapping_dates_in_load_and_silver` test (`partition_by`, `start_column`, `end_column`), both ends included. Both judge the load against `hypothetical_silver_after_this_load` (`macros/`), what silver would hold if the load were published: the load, and silver's rows it does not replace by `unique_key`, every column listed by name (`dbt_utils.star`), as Databricks documents no union by name. Data tests are used instead of constraints: silver has none, and no index, as Databricks has none (D11). Nothing writes to the dbt layers outside `dbt build` (the jobs' own code writes only bronze and `control`), so a constraint would only repeat a test.
- Python: one class per file, file in snake case, class in PascalCase. Test files are `test_<module>.py`, with a name that is unique across `python/tests/`.
- Seeds: `seeds/seed_<name>.csv`, with a yml next to it, `seed_<name>.yml`, that declares every column's type (`column_types`), the types gold has, so no `ref_` casts and a changed value cannot change a type; its description and data tests are on its `ref_`, never on the seed. A csv is named after what it holds (`seed_relative_position_values`). The reference data is one view per seed or combination of seeds in `models/ref/`, `ref_<name>` in `silver`: it selects from the seeds (`ref_rooms`) or combines their rows (`ref_absolute_positions`), and its yml holds every data test of the reference data, written once. A part of a `ref_` is not a view of its own: a test against only some of its rows uses `relationships_where_with_context` (`tests/generic/`) with a `to_condition`, such as a plants batch's room against `ref_rooms` where `assigned_stage = 'flowering'`. Staging and silver test against the `ref_` models, gold publishes them: each `dim_<name>` is a table that selects from its `ref_`, with a contract (names and types), descriptions and its primary key, and no other data tests. Gold is the only layer the readers use, so a `dim_` exists even when it equals its `ref_`; it is free to reshape it, and staging and silver never depend on gold. A fact's key, nulls and ranges are guarded by the staging tests of its dataset; in gold its primary key is its business key, and its foreign keys point at the dimensions. Silver has no foreign key to a `ref_`: a view has no constraints, and recreating a table drops every foreign key pointing at it with `CASCADE`, and an incremental silver never creates its constraints again. Instead the `relationships` test is on staging and judges the load: a load is judged once, so a row removed from a seed later does not fail rows already in silver. Gold judges it again: each foreign key, and each column that names a dimension without one (`dim_plants_batches.room`, a dimension points at no other), has an `elementary.relationships_with_context` test to its `dim_`. A seed row removed while silver still names it fails `setup_warehouse`'s build, and every later `publish` that rebuilds the gold model naming it: the model is rebuilt with the orphan, its test fails, and the models after it are skipped and keep their previous rows. That load ends `failed` with its rows already in silver, until the seed gets the row back or the rows naming it are replaced. Gold's joins to the dims stay left joins, so the test reports the orphan instead of a join dropping its row. The gate into silver is the job running `publish` only after the audit passed, not dbt skipping a model after a failed test, so silver needs no `-- depends_on` on the `ref_` models. After a seed change, deploy the bundle and run the job `setup_warehouse` (the seeds and every model, without the data tests of a load), never while a load runs: it rebuilds gold from silver, so every dim and fact takes the change at once. The setup build drops and creates every seed (`+full_refresh: true` in `dbt_project.yml`), so a changed type needs nothing more.
- Constraints: the hand-written DDL declares none, as Databricks enforces no key. A gold model's keys are `constraints:` in its yml, on its contract: `primary_key` and `foreign_key` (`to: ref("dim_<name>")`, `to_columns`) at the model's level, named `<table>_pk` and `<table>_<column>_fk`, and `not_null` on each primary key column. Databricks records the keys in Unity Catalog without enforcing them, so the readers (Excel, Power BI, Catalog Explorer's diagram) see them, and nothing in the pipeline relies on them: staging's tests and the `ref_` tests keep its primary keys true, and a `relationships` test on each foreign key (above) keeps its foreign keys true: gold's only data tests, as they judge what can change after a load, the seeds. Every other rule is tested before gold. A gold model must not repeat a row: each of its joins matches at most one row, on a key unique before gold or on a condition a staging or `ref_` test keeps to one match. That is the model's code, checked when it is written, not by a data test. Each build of a table declares its keys again. Recreating a table drops, without a word, every foreign key pointing at it; dbt counts a foreign key's `to:` as a dependency, so any build of `<model>+` rebuilds the tables that hold them and declares them again. A table whose build fails keeps its old rows, without the foreign keys a rebuilt parent dropped, until its next build. The primary key of a `dim_` is its natural key, of a `fct_` its business key. `row_id` is unique, but not declared: dbt declares no `unique` constraint on Databricks. Each staging model tests it within the load (`elementary.expect_column_values_to_be_unique_with_context`): ingest gives it, so a duplicate is the pipeline's bug, never the file's. dbt cannot declare a test for every model in `dbt_project.yml`, so each staging yml has its own. Silver has no constraints.
- Readers of gold: every reader outside dbt (an app, an Excel sheet) is an exposure in `models/exposures.yml`, `depends_on` each model it reads, with `owner: {name: dw}`. That is the data contract between the warehouse and the reader: a reader that starts reading a model adds it in the same change, and `dbt ls --select +exposure:<name>` lists what a change to the warehouse can break.

## SQL style

- dbt models: small CTEs joined back together, not a chain where each CTE carries every column forward with `select *`:
  - First, one import CTE per `ref()`, named after the model it reads (`journal_entries`, `plants_batches`).
  - Then CTEs named with a verb (`assign_room`, `assign_dates`), each doing one thing, with a lowercase `--` comment saying why. Each one returns `row_id` and only the columns it adds. It can build on another one, as `assign_plants_batch` reads `assign_room`.
  - The final select starts from the import CTE, left joins each of these CTEs on `row_id`, so no row is dropped, and lists its columns explicitly, so helper columns are not exposed. Every column there has an `as`, even when the name does not change (`assign_load.dataset as dataset`), so the output's names read in one column. Inside a CTE `as` is optional. The linter's `aliasing.self_alias.column` is off for this (`data_build_tool/.sqlfluff`).
  - Each of these CTEs must return at most one row per `row_id`, or the join repeats the row.
- Do not repeat logic across CTEs: compute a value once and reuse it.
- Before writing SQL or Jinja for a common pattern (pivot, unpivot, date spine, surrogate key, union of relations, deduplication, a column list from a relation), check the installed packages (`packages.yml`) for a macro that does it, dbt_utils first, and use it, with a short comment when an argument is not obvious. Write it by hand only when no macro fits, and say why in a comment (such as `pivot` writing its own alias, so nothing can wrap it). Example: `fct_journal_entries__daily` pivots with `dbt_utils.pivot`. The same holds for data tests (dbt_expectations, dbt_utils, Elementary, above) before a test in `tests/generic/`.
- Repeated column lists go in a Jinja `{% set %}` list and a loop.
- Hand-written DDL (`databricks/src/setup_warehouse/create_tables/create_tables.sql`): uppercase keywords, `CREATE TABLE IF NOT EXISTS`, never `CREATE OR REPLACE` (append-only tables refuse it). It is not formatted by any tool.
- A bronze table declares the load metadata columns first (`docs/GLOSSARY.md`), then only the columns the source sends, every one `STRING`, with `TBLPROPERTIES ('delta.appendOnly' = 'true')`. Databricks has no table inheritance and enforces no key. The list of the load metadata columns is declared three times, once per language, each naming the other two: bronze's DDL, `LOAD_METADATA_COLUMNS` in `databricks/src/load_dataset/ingest/ingest_delivery.py` and the `load_metadata_columns` var in `data_build_tool/dbt_project.yml`.
- `dbt format` (layout) and `dbt lint` (every rule, reported) are the only SQL tools, run from `data_build_tool/`: do not add another formatter next to them. They read `data_build_tool/.sqlfluff`, SQLFluff's format and rule codes, as SQLFluff does not run on dbt v2 (D21). A cast is `::`, not `cast()`; `group by` and `order by` name their columns, never a number. The hand-written DDL is not formatted by any tool.


## Python style

- Comments are lowercase `# ` lines above the code they explain.
- Database errors are caught per exception type, printed with context, and re-raised.
- A function used only inside its module starts with `_`.
- A function is named with a verb, where one fits: `get_bronze_column_names`, `read_query`, `draw_walk_page`.
- A query is a `.sql` file of its own in a `sql/` folder next to the module that runs it, read once at import with the task's own `read_query` (`databricks/src/load_dataset/ingest/queries.py`), its comment as `--` lines at the top. Values are bound to named markers, `:name`, never pasted into the text; a table is `identifier(:schema_prefix || '_bronze.…')`. Only what SQL cannot bind is a `{name}` the code fills, such as the column list of `insert_bronze.sql`, taken from bronze's own columns. No tool lints them: `dbt lint` reads only the dbt project.

## The Databricks jobs

Everything the bundle deploys is in `databricks/`:

```
databricks/
    databricks.yml                  the targets, the variables, the schemas and the landing volumes
    resources/<job>.job.yml         a job: its tasks, their order, parameters, retries and packages
    src/<job>/<task>/<task>.py      what a task runs, a script or a notebook, or <task>.sql
                     <module>.py    what only that task uses
                     sql/           the queries its python runs
    tests/<job>/test_<module>.py    the unit tests
```

- A job has one name, its `.job.yml`, its key there and its folder in `src/`: `load_dataset`.
- A task is named with a verb: `ingest`, `audit`, `record_outcome`. Its folder has its name, and so does the file it runs: `record_outcome/record_outcome.sql`. Several tasks that run one file with other parameters share a folder, named after what it does.
- The `.job.yml` holds no logic, only what is around a task. A dbt task is the one without a folder: Databricks takes its commands from the yml only, and its code is the dbt project.
- A task's Python imports only the modules of its own folder, by their bare name: Databricks puts no other folder on the import path, and a script has no `__file__` there (an imported module has). What two tasks need is kept small enough to write in each.
- A whole task that more than one job runs is in `src/_shared/<task>/`.
- A job that ends with what another job does runs that job, with a Run Job task (`run_job_task`, the job's id as `${resources.jobs.<job>.id}`), never a copy of its tasks: `reset_database` ends with `run_setup_warehouse`. A job of one target only is declared under that target in its `.job.yml`.
- A notebook is a `.py` file with `# Databricks notebook source` as its first line, never an `.ipynb`: it reads in a diff and ruff checks it.
- The tests run in the jobs' own venv: `/opt/venvs/databricks/bin/python -m pytest databricks/tests`. A task folder with Python is added to `pythonpath` and ruff's `src` in `pyproject.toml`, so a module's name is used once across the tasks.

## Web apps

The NiceGUI web apps in `python/src`, the data collection programs, one server for all of them:

```
python/src/
    _shared/              what more than one web app uses
        main.py           the server: every web app's web_app.py imported, ui.run
        settings.py       what every web app shares: TIMEZONE, VERSION, CATALOG, SQL_WAREHOUSE_ID,
                          DATABASE_ENDPOINT, DATABRICKS_APP_PORT
        persistent_setting.py  a setting a person changes while the app runs (PersistentSetting), declared in
                          settings.py with its default, kept in the web apps' database
        core/             the shared behaviour: the clock (clock.py), the web apps found by their folders and what
                          each declares (web_apps.py, WebApp), the draft (draft.py, Draft, and its row,
                          work_in_progress_row.py), the warehouse (warehouse/: databricks_api.py, the one client of
                          Databricks; the rooms; a load, its steps, its outcome and failures; a draft's submission,
                          submission.py; the queries in sql/), the web apps' own database (database/: lakebase.py,
                          the one place a statement is sent from; walk_rows.py, the walks' tables; saved_settings.py)
        pages/home/       the page at /: every web app, a link to its start under its title
        ui/               the shared elements: status bar (title, Back), page layout, confirm dialog, the grid of a
                          draft, the submit flow with the load dialog and load report box, the failure tooltip, and
                          the submit page that puts them together (submit_page.py)
    <web app>/            one per web app, named after it, such as journal_entries
        web_app.py        its pages imported, WEB_APP: its title and its start
        page_urls.py      every url of the app, once: the patterns of @ui.page and the functions that fill them
        settings.py       its own settings, its TITLE included. no NiceGUI: core/ reads it
        core/             its behaviour: its row class and draft class at least
        pages/<page>/     one folder per page: <page>_page.py, its route, and ui/, the elements only it uses
```

- A new web app: a folder with `web_app.py` (`WEB_APP`), `page_urls.py`, `settings.py` (`TITLE`), a row class and a draft class in `core/`, its walks' tables (`create_webapps_tables.sql`), and a page that calls `draw_submit_page` (`_shared/ui/submit_page.py`) with what differs: its title, where Back goes, what a cell takes. The grid, Submit, the load, its failures and the status bar come with it.
- What differs per dataset is an argument of the shared code (a page's, the grid's `read_cell_input`), not a subclass that overrides a method; a dataset subclasses only the draft's row and the draft.
- The clock is read only through `_shared/core/clock.py` (`now`, `today`), urls only through the app's `page_urls.py`, Databricks only through `databricks_api.py`.
- A draft's columns are its row class's fields, one per column of the bronze table, in its order, then `record_index`, the walk's table's key (each row's place in the draft, 0 for the first): declared once in Python, checked by the load's ingest against bronze's columns. `record_index` is no row's field, so the grid does not show it; the load sends it back with each failing row, and the grid finds the row by it, its grid row id.
- Reference data is read from the warehouse, with a query on the SQL warehouse (`databricks_api.query`), the first time a page needs it, once per process, such as the rooms (`_shared/core/warehouse/rooms.py`): never a copy of a seed kept by hand. Nothing is read as the server starts.
- Everything of one web app lives in its folder, and `_shared/` names no web app. A new web app is a new folder with its `web_app.py`, which `_shared/core/web_apps.py` finds: nothing in `_shared/` changes, and `/` lists it.
- Every route of a web app is under `/<web app>`, its folder's name: its start at `/<web app>`, the rest below it (`/journal_entries/<walk>`). `/` is `_shared`'s.
- A web app imports from `_shared/` and from its own folder, never from another web app.
- Code moves to `_shared/` once a second web app uses it, not ahead of time: the pens stay in `journal_entries/` until another web app takes one.
- `_` only on `_shared/`, so it sorts above the web apps. The names inside it have none.
- In every `core/`, the behaviour, without NiceGUI (ruff's `TID251`, `pyproject.toml`); how it is shown in `pages/` and `ui/`.
- Imports are from `python/src`, on `PYTHONPATH` in every image: `from _shared.core.warehouse import load_dataset`, `from journal_entries.core.walk.walk import Walk`.
- No `__init__.py`: a folder imports as a package without one. The exception is `python/tests`, where two test files of the same name need one each.

## Drafts and the web apps' database

A web app's draft is a walk, the latest version of its rows, in a table of its own in the web apps' database, Lakebase's Postgres, a project per environment (D42). Its load reads the table itself, through Unity Catalog. A file to load by hand lives in its dataset's landing volume, `/Volumes/<catalog>/<catalog>_landing/<dataset>/` (D8), put there through the Databricks UI or `databricks fs cp`; the web apps write none. There is no local folder of files to load.

```
the web apps' database (Lakebase, a project per environment: webapps-dev, webapps-prod)
    webapps.settings                   the persistent settings that were set
    <dataset>.<walk>                   a walk's rows, such as journal_entries.morning, grosens_readings.grosens:
                                       day, record_index (the key), then bronze's columns, every one text
the same database in Unity Catalog (webapps_<catalog>, read-only, registered by the owner)
    <dataset>.<walk>                   what a load reads: load_dataset with source=lakebase, source_name=<walk>
landing volume (/Volumes/<catalog>/<catalog>_landing)
    <dataset>/<any name>.csv           a file put there by hand: load_dataset with source=file, source_name=<file>
```

- The web apps read and write their walks' rows in Postgres, and start and follow their loads through the Jobs API. The job gets a dataset and a walk's name, and reads the rows through Unity Catalog: never through the app.
- The sign-in: the Databricks App's is a service principal of its own, which Databricks puts in its environment; the local server's is the pipeline's, `DATABRICKS_*` in the env file.
- The tables are made by the job `setup_warehouse` (`databricks/src/setup_warehouse/create_webapps_tables/`), whose service principal owns them. The app only reads and writes rows; a server makes no table. A new walk is a new table there, with its grant.
- The database is never read on a timer or in a binding (`lakebase.py`): that would hold the page at each read, and keep the database from going to sleep. What such a place needs is kept in memory.
- A save writes its own row, by its key (`walk_rows.py`). Making the walk new and making it ready for Submit write every row in one transaction.
- Submit asks, every time, whether the rows may replace what was already submitted (Cancel, Don't overwrite, Overwrite): only the warehouse knows what was sent, by whom or by hand. The answer is the load's `allow_overwrite`. Then the rows are made ready and `load_dataset` started with `{dataset, source: lakebase, source_name: <walk>, allow_overwrite}`.
- Nothing deletes a walk's rows after Submit: they are what bronze got. A walk is made new only when it has none, or when its last run has ended and started before today (`submission.open_draft`); one never sent goes on. If Postgres loses its rows, the walk starts new: what was sent is in bronze and silver.
- A draft's state is read from its rows and its walk's last run, whose id Submit saves in `webapps.settings` once the run has started (`<dataset>.<walk>.last_run_id`, `submission.py`). Starting the walk again deletes the id in the same transaction as the new rows, so new rows never meet an old run. Databricks not reached keeps the rows as they are.
- The pipeline never moves or deletes a file of the landing volume, loaded or refused. Bronze and `ctl_loads.content_hash` keep every load.
- **One tab per draft.** Two tabs on different rows of a draft keep both their values: a write changes its own row only. On the same row the last one stays, and no tab shows the other's values until it is loaded again. The tab that submits cannot edit until its load ends: its load dialog stays open, and a page that opens follows the run. A second tab already open on the same draft follows no run and stays editable: an edit before `ingest` reads the table goes into the load unseen; one after it is in the rows but not in bronze. Keep a draft open in one tab.
