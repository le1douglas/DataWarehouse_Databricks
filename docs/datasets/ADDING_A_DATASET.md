# Adding a dataset

Instructions for the engineer: how a new dataset gets into the warehouse, from the first conversation with the domain expert to its first load in prod. A new source is added one dataset at a time: each kind of data it sends is a dataset (`docs/GLOSSARY.md`).

There are two documents:
- **this guide**, the same for every dataset: what you build, in what order, and how you know it works.
- **the form**, `docs/datasets/ADDING_A_DATASET_FORM.md`: what you and the domain expert fill in together, about their data and their work. Everything built follows from its answers.

This guide names no real dataset. The models, the apps and the tests in the repo are the examples to read next to it. When a step turns out wrong, correct it here.

## How it runs

**Design every layer first, then build them in order.** The layers depend on each other both ways:
- gold's precision limits staging's ranges: a value staging accepts must not round to one it refuses. With "above 0" and 2 decimals in gold, `0.001` passes and then shows as `0.00`.
- a web app takes its columns from bronze: built before it, it needs a column list of its own, replaced later.

| Phase | Steps | Gate: what is judged |
|---|---|---|
| [1. Design](#phase-1-design) | the form, the design, names and glossary, branch | the form, agreed by the domain expert; the design of every layer |
| [2. Bronze to silver](#phase-2-bronze-to-silver) | bronze, landing volume, reference data, staging, silver, build, test loads, odd input | each test load's outcome, each message |
| [3. Web app](#phase-3-web-app) (only if one writes the dataset) | the shared code, the app against bronze, its tests | the page, a real Submit on dev |
| [4. Gold](#phase-4-gold) | the dataset's own gold models, build, test loads through gold | the gold tables |
| [5. Readers](#phase-5-readers) | the gold models it changes, exposures, Excel, Power BI | the sheets and reports on dev |
| [6. Release](#phase-6-release) | docs, commit, merge, release, first load on prod | the first load on prod |

**At each gate**, bring the dataset's doc up to date, and move what the phase showed about this guide into the guide.

### Who does what

- **The domain expert**: what the data means, its rules, the words of its messages, and whether the result is right. They are asked again at the gates of phases 2 (the messages), 3 (the page) and 5 (the sheets and reports).
- **The engineer**: everything else. What runs on Windows (the setup scripts, Excel, Power BI), anything on prod, and every commit, merge and release are always the engineer's own.
- **Claude**, when the engineer works with it: the code and the docs, the deploys and job runs on dev and reading their results, in the dev container, on a `feature-*` branch. A phase runs from the engineer's go to its gate: the go is the OK for every change its steps name. Claude stops earlier only for a decision the dataset's doc does not hold, or a change outside the phase's steps. At the gate it reports, and the next phase waits for a new go.

### The dataset's doc

`docs/datasets/<DATASET>.md`, tracked by git: a copy of the form, with the engineer's part added below it.

The form's part holds what is true now. A changed answer is rewritten in place, agreed again with the domain expert, and the old one goes to the decisions.

The engineer's part:
- **Status**: one line per phase, not started, building, at the gate or done, with its date.
- **Design**: how the answers become layers (step 1.2).
- **Decisions**: dated, with who decided and the options rejected.
- **Log**: what went unexpectedly, and what this guide could say. Emptied into the guide at each gate.

## Phase 1: Design

Gate: the form agreed by the domain expert, no open question left that changes a layer, every layer designed.

### 1.1 The form

Copy the form to `docs/datasets/<DATASET>.md`. Ask for the examples beforehand and fill in what they show (the columns, their apparent kinds, example values), so the conversation is about what they do not show. Then go through it with the domain expert, starting from their work, not from the columns. If you can, watch the work being done once: the exceptions show there.

What to listen for, and what each answer decides:

| Form | Decides |
|---|---|
| 1. The work today | whether a file or a web app fits, and what the readers really need |
| 2. Examples | bronze's columns, and the first test files. Keep them out of git: in the scratchpad, then in dev's landing volume |
| 3. How the data will arrive | the source of the load, the row count's test, and how strict staging is (below) |
| 4. What one row is | the grain and the business key. A row sent again replaces the older one only when the load allows overwrites |
| 5. The columns | staging's types and column tests, reference data, gold's precision |
| 6. Dates and times | whether a time can be read at all: one without an unambiguous zone is refused, never assumed local. `local_date`, the day as the source wrote it |
| 7. When a value is missing | which columns are required. Empty and `n.a` both become null from staging on, so if they mean different things, a column must say so |
| 8. What is right and what is wrong | the data tests, their messages, and what staging maps |
| 9. The web app | the draft, `reading_status`, the page |
| 10. What should come out | gold, the existing models it changes, the exposures |
| 11. Words | the names and the glossary |

**How strict staging is** follows from who writes the data:
- **a program of ours**, such as a web app: anything off is a fault of the program, refused. Only what its own format needs is mapped.
- **a person**: only what is unambiguous is mapped (a missing hyphen in a code, `dd/mm/yyyy` to ISO), anything else is refused and fixed in the file.
- **a program that is not ours** and cannot be fixed at its end: see [Not covered yet](#not-covered-yet).

**Explain the refusal to the domain expert**: one row that breaks a rule refuses the whole delivery. A rule they describe as "usually" is not a rule.

### 1.2 The design

Written in the dataset's doc, under the form:

- **The source**: a file (a csv with a header row, `,`, UTF-8, `"` as quote), or a web app's draft. Anything else is not covered yet.
- **The grain per layer**: what one row is in bronze, staging, silver and gold. It can change: per submission in bronze, per day in silver.
- **The business key**: the columns sent, or columns staging derives, such as `local_date`.
- **The columns per layer**: bronze's as sent, staging's with their types, what staging derives and drops, gold's with their precision. Each range's ends, rounded to gold's precision, must stay inside the range. The decimal separator is `.`, and silver keeps 2 decimals, as staging's are `decimal(10,2)`: a dataset that needs more revisits that choice.
- **The rules**: one row per rule of the form, by its number, with its data test, its message and a bad value that breaks it. Add the rules the form implies and does not list: each required column, each cast, each link, the row count, the business key. Steps 2.4 and 2.7 are written from this table.
- **The mapping**: what staging changes without a word. Anything not listed is refused.
- **Gold**: a dimension (it describes a thing) or a fact (it records what happened), which rows reach it, its keys. A web app's dataset sends every row, skipped included, with `reading_status`.
- **Existing gold models it changes**: for each, what changes, which exposure reads it, and what it shows when only one of its datasets has rows.
- **The web app**, if one writes the dataset:
  - what one draft holds, and how many drafts there are.
  - `reading_status` (CLAUDE.md, Data rules): its values besides `in_progress`, `measured` and `skipped`, what makes a row each, and what each requires of the other columns, each a rule in the table.
  - a row still `in_progress` at Submit: the app makes it skipped, or Submit waits until there is none.
  - what the app sets itself, what it maps, and which keystrokes it refuses.

A value that cannot be cast becomes null, without a word where null is allowed (`docs/REMINDERS.md`): for an optional column, decide how the writer refuses it.

### 1.3 Names and glossary

- The dataset's name: plural, snake case, the same everywhere (`docs/CODING_STANDARDS.md`, Naming). It gives `brnz_`, `stg_`, `slvr_` and the gold models their names, the `dataset` parameter of the job `load_dataset`, and a web app's folder and url.
- `docs/GLOSSARY.md`: the domain expert's words, with what to avoid, in a section of the dataset's own.

### 1.4 Feature branch

`feature-<name>` from `dev` (`docs/GIT_STANDARDS.md`, the skill `git-create-feature`).

## Phase 2: Bronze to silver

The dataset loadable on dev from a file, before any code writes one. Gate: each test load as expected, and each message judged, with the domain expert: does it tell the person who sent the data what to fix?

### 2.1 Bronze table

Bronze is the data as sent, not the model: one column per column sent.

- `databricks/src/setup_warehouse/create_tables/create_tables.sql`: `CREATE TABLE IF NOT EXISTS IDENTIFIER(:schema_prefix || '_bronze.brnz_<dataset>')`, with:
  - the load metadata columns first, `row_id` and `load_id`, as the other bronze tables declare them.
  - one `STRING` column per column sent, spelled as the header spells it: `ingest` refuses a header that is not these columns, each once, in any order. A row number, when the source sends one, is one of them.
  - for a web app's dataset, `reading_status` as the first of them, and no `record_index`, which is only the draft's.
  - the same `TBLPROPERTIES` as the other bronze tables (append only, column mapping by name).
  - a column staging derives is not here, a column staging drops is.
- `data_build_tool/models/sources.yml`: the table, with a description (what is sent, one row per what).
- Applied to dev by the job `setup_warehouse`, its task `create_tables` (2.6).
- `IF NOT EXISTS` never changes a table that exists. While the columns are still being settled on dev, a changed list needs the table dropped by hand on dev first, with its test rows. Once the table is in prod, changing it is an `ALTER TABLE` next to the create, not covered yet.

No list names the datasets: `load_dataset` takes a new one once its bronze table exists, and its `audit` needs the staging model (2.4).

### 2.2 Landing volume

Where the files are dropped: a volume named after the dataset, `/Volumes/<catalog>/<catalog>_landing/<dataset>/`, in each environment's catalog. A file stays there, loaded or refused. A web app writes no file there, but its dataset has a volume too, for the test files and files put there by hand.

- `databricks/resources/warehouse.volumes.yml`: the volume, under `volumes`, declared as the others are. Then a deploy from the dev container (`databricks/README.md`, step 3): `dev` now, `prod` with the release.
- A file gets there through the workspace's UI (Catalog, the volume, Upload to this volume) or from the dev container: `databricks fs cp <file> dbfs:/Volumes/dev/dev_landing/<dataset>/<file>`.
- A file's load has `source=file`, and its `source_name` is the file's name alone. `ingest` refuses a name with a `/`, a `\`, a glob character (`* ? [ ] { }`), or one that starts with `_` or `.`, which Databricks reads as an empty file.

### 2.3 Reference data

Only when a column must be one of a list, and only for a list that does not exist yet: reuse a `ref_` that fits.

- `data_build_tool/seeds/seed_<name>.csv` and `seed_<name>.yml`: plain data, and every column's type (`column_types`), the types gold has; no data tests, they are on its `ref_` (`docs/CODING_STANDARDS.md`).
- `models/ref/ref_<name>.sql` and `.yml`: a view of the seed (or of several combined), with every data test of the reference data.
- `models/gold/dim_<name>.sql` and `.yml`: a table selecting from its `ref_`, with its contract and primary key.
- Only part of a list is allowed: a `relationships_where_with_context` test with a `to_condition` in step 2.4, not a view of its own.

### 2.4 Staging

The only code written for one source. `docs/CODING_STANDARDS.md` (Naming) holds the rules; the existing models show them.

`models/staging/stg_<dataset>.sql`, CTEs in this order:
- a comment at the top: who writes the data, what is mapped, and that anything else fails a data test.
- `select_load`: `{{ select_staging_input(source("bronze", "brnz_<dataset>")) }}`: the load the job names, or a web app's draft when it checks it (`macros/select_staging_input.sql`).
- `nullify_empty`: every column, `nullif(<column>, '')`; free text `nullif(trim(<column>), '')`. `n.a` becomes null later, in `cast_select`.
- one CTE per mapping, named with a verb (`normalize_<column>`, `map_<column>`), with a comment saying why.
- a `dd/mm/yyyy` date: reordered to ISO before the cast. `docs/REMINDERS.md` says this becomes a macro when a second dataset needs it: decide then.
- a datetime: `assign_local_date`, the first 10 characters of the text, before the cast. The cast itself needs a zone that cannot be misread (`macros/cast_select.sql`).
- last: `{{ cast_select("<last cte>") }}`, which keeps only the yml's columns, cast to their types.

`models/staging/stg_<dataset>.yml`: every column the model returns, which can differ from bronze's, each with its `data_type` (`string`, `int`, `date`, `timestamp`), and every decimal `decimal(10,2)`: a bare `decimal` or `numeric` is `decimal(10,0)` on Databricks, whole numbers. A value with more decimals is rounded before the data tests see it, so a range's end is judged rounded (`10.004` passes "between 0 and 10"). The contract is enforced, so the build fails on a column left out.

Then the data tests of the design's rules table, each with `config.meta.description`, the message the sender reads, in the form's words. A web app's user reads it on their draft, so it never says `the file`.
- on the model:
  - the row count: `dbt_expectations.expect_table_row_count_to_equal` or `_to_be_between`.
  - `unique_business_key_in_load_and_silver` and `warn_overwritten_rows`, which read the key from silver's yml (step 2.5). The key's fields are written in the description too: change both together.
  - other columns unique together: `unique_columns_in_load_and_silver`.
  - date ranges that must not overlap: `non_overlapping_dates_in_load_and_silver`.
  - rules across columns: `elementary.expression_is_true_with_context` (with a `where:` when the rule holds for some rows only), `elementary.expect_column_pair_values_A_to_be_greater_than_B_with_context`. A rule on the model names its columns only in its expression, so a web app shows its failure on the row, on no cell: a rule that must point at a cell is a column test.
- on each column:
  - `unique_with_context` on `row_id` (`tests/generic/`), as on every staging model: ingest gives it, so a duplicate is the pipeline's bug, never the sender's. Not Elementary's unique test, which cannot compile on the `ephemeral` staging of a draft's check.
  - `elementary.not_null_with_context` on every required column. A value that cannot be cast is null too, so its message names both: `<column> is missing or not a whole number`.
  - a format: `elementary.expect_column_values_to_match_regex_with_context`.
  - a range: `dbt_utils.accepted_range`. Its `inclusive` is for both ends: a range open at one end only is two tests, two messages.
  - a link: `elementary.relationships_with_context` or `relationships_where_with_context` (`tests/generic/`).
- a rule on two columns, tested so the failure names the cell (a web app highlights it):
  - both or neither: a `not_null` on each, with `where: "<other> is not null"`, not one expression on the model. It also refuses a value that cannot be cast while its pair is there.
  - one at most the other: `expect_column_pair_values_A_to_be_greater_than_B_with_context` with `or_equal`, both cells named.
- only tests that return whole rows, so a failure has its `row_id` (`docs/REMINDERS.md`, Observability).
- a threshold is written in its test and in the test's message. It is a var in `dbt_project.yml`, named and commented, only when several files use it or it is expected to change.
- no `: ` in a description: yml reads it as a mapping and the parse fails. Rephrase (parentheses) or quote it.

### 2.5 Silver

- `models/silver/slvr_<dataset>.sql`: `select * from {{ ref("stg_<dataset>") }}  -- noqa: AM04`, with the same comment as the others.
- `models/silver/slvr_<dataset>.yml`: descriptions, no types or tests, and `config.unique_key`, the business key, declared only here. `merge` replaces a row by it.

### 2.6 Build on dev

- `dbt parse`, `dbt lint` and `dbt format`, as CI runs them: a lint warning fails it.
- No `load_dataset` run queued or running, then a deploy, as the jobs run the deployed copy, and a run of `setup_warehouse`: it creates the staging view, silver and gold empty, and rebuilds the rest of gold from silver. A `dbt build` by hand is unsupported.

  ```bash
  cd /usr/app/databricks
  databricks jobs list-runs --active-only     # no run of load_dataset
  databricks bundle deploy -t dev
  databricks bundle run -t dev setup_warehouse
  ```

- Done when the run succeeds and `bronze.stg_<dataset>` and `silver.slvr_<dataset>` exist, empty.

### 2.7 Test loads on dev

One load at a time, each a file in `/Volumes/dev/dev_landing/<dataset>/`. The files are written by a script from the good example, one bad value per row of the design's rules table, and a loop runs each load and waits for it. Both live in the scratchpad (`docs/REMINDERS.md`, the test helpers).

```bash
cd /usr/app/databricks
databricks bundle run -t dev load_dataset --params dataset=<dataset>,source=file,source_name=<file>.csv,allow_overwrite=false
```

| File | Expected | Where to look |
|---|---|---|
| the good example | `published`, its rows in silver | `ctl_loads__current`, the tables |
| the same file again | `refused_at_ingest`, loaded before | the `ingest` task's log |
| a header with a column missing, extra or misspelled | `refused_at_ingest`, the header | the `ingest` task's log |
| the header only | `refused`, the row count | the `audit` task's log |
| one bad value per row of the rules table | `refused`, each failing test and its row count | the `audit` task's log |
| a row whose business key is already in silver, `allow_overwrite=false` | `refused`, `warn_overwritten_rows` | the `audit` task's log |
| the same, `allow_overwrite=true` | `published`, the row replaced, with a warning | the `audit` task's log |
| the domain expert's bad examples | `refused`, for the reasons they gave | the task logs |

```sql
select load_id, dataset, state, recorded_at from dev.dev_control.ctl_loads__current order by recorded_at desc limit 5;
```

A failing test's rows: its compiled SQL, from the `audit` task's log or `dbt compile`, run in the SQL editor with the load's `load_id` in place of the var.

Each test load stays in dev's bronze (append only). `reset_database` (dev only) empties dev's warehouse afterwards, every dataset's, if you want it clean.

### 2.8 Odd input

The rules table tests what was thought of; this tries what was not, as a person or a careless writer would send it. Each value in a file of its own or one per row, each outcome written in the dataset's log:
- each range's ends, just inside and just outside, and with more decimals than gold keeps.
- digits of other scripts (`３`, `٤٥`), a lone separator (`.`), `1e5`, `-1`, `00045`, a leading or trailing space, markup (`<b>5</b>`).
- each of these in a column that may be empty, alone and with its pair empty: where it passes as null, the writer must refuse it (`docs/REMINDERS.md`).

A value that passes and should not: a new rule, agreed with the domain expert and added to the form, then its test, and its row in step 2.7's table.

## Phase 3: Web app

Only for a dataset a web app writes. Built on phase 2: bronze gives the app its columns, staging makes a Submit on dev a real load. Gate: the domain expert, or whoever will use it, does their work on the page; a Submit on dev with a bad value is stopped by the check, its failures on the right cells and nothing sent; once corrected, its load ends `published` in Databricks.

The folders and their rules are in `docs/CODING_STANDARDS.md` (Web apps, Drafts and the web apps' database), NiceGUI's own in its guide (https://nicegui.io/llms.txt); the paths below are from `python/src`.

### 3.1 The shared code

Anything of an existing app the new one needs moves to `_shared/` first, as a step of its own, planned with what it drags along. The existing app's behaviour stays unchanged, checked before the new app starts.

### 3.2 The app against bronze

What the app reuses:
- `Draft` (`_shared/core/draft.py`): the draft's rows, made new or kept as a page opens, a row saved on every edit, made ready for Submit.
- `submission.py` (`_shared/core/`): the load started, a run of the job `load_dataset` with `source=lakebase` and the draft's name. The app never reads the load: a draft that passed its check is assumed published, and the user's part ends there.
- the check at Submit (`_shared/core/warehouse/draft_check/`): every test of `stg_<dataset>`, as `setup_warehouse` compiled them, run on the draft's rows. Nothing to write for a new dataset: its staging and yml are the check.
- `_shared/ui/`: `SubmitFlow` (the check, the question whether to overwrite, the submit dialog and the report box), `DraftGrid`, `FailureTooltip`, `StatusBar`, `ConfirmDialog`.

What you write:
- **the drafts' tables**, in `databricks/src/setup_warehouse/create_webapps_tables/sql/create_webapps_tables.sql`: a schema named after the dataset, one table per draft, named after it, with `record_index` (the key: the row's place in the draft), then bronze's columns, every one text, and the app's grants. Then a deploy and `setup_warehouse`.
- **the app's folder**, `<dataset>/`, with its `web_app.py`, which the server finds (`_shared/main.py`).
- **its row class and its draft class**, in `<dataset>/core/`: the row declares one field per bronze column, in its order; the draft names its dataset (`DATASET`), its row class (`ROW`), its rows' keys (`get_keys`), and its own rules for making the rows ready, if it has any. A row class that drifts from bronze is caught by the load: ingest refuses columns that are not bronze's.
- **its pages**, in `<dataset>/pages/`: a grid on `DraftGrid`, with what a cell takes and how it is written (`read_cell_input`), or a form of its own. They follow the order of the work in the form.

The web apps read the checks as they start: run them again after each `setup_warehouse` that changes the dataset's staging.

### 3.3 Its tests on dev

- the page and its edits, in Chrome on dev (`localhost:8085`, the `webapps` container, once it runs the new code), then on the Databricks App, once the bundle is deployed and the app is run again (`databricks/README.md`, step 6), on the device the form names.
- a real Submit on dev: one stopped by the check, its failures shown on the cells and no run started, then the same draft corrected and `published`.
- step 2.8's odd input, typed at the page: what the app refuses at the keystroke, and what it lets through to staging.

## Phase 4: Gold

The dataset's own gold models, from its silver. Gate: the gold tables on dev, looked at against the form's part 10.

### 4.1 The gold models

`models/gold/dim_<dataset>` or `fct_<dataset>`, `.sql` and `.yml`:
- the sql: import CTEs, one per `ref()`, then one CTE per step, left joined back on `row_id` (`docs/CODING_STANDARDS.md`, SQL style). Joins to the dims are left joins: a seed changed after the load must not drop the row.
- the precision of the dataset reduced here, not earlier: `date_trunc('SECOND', ...)`, `::decimal(4, 2)` (rounded half away from zero).
- a day is `local_date`, never a timestamp's: on Databricks that is UTC's day. Today is `cast(convert_timezone('{{ var("timezone") }}', current_timestamp()) as date)`, never `current_date()`, also UTC's.
- a pivot (`dbt_utils.pivot`) aggregates with `max`, not `any_value`: Databricks' `any_value` keeps nulls, and every other value's row is null in the pivot's `case`.
- the yml: every column with its `data_type` (sized types allowed here), a description, `constraints:` with a `primary_key` on the business key (its columns `not_null`) and a `foreign_key` to each dim, each foreign key column with an `elementary.relationships_with_context` test to its dim, gold's only data tests (`docs/CODING_STANDARDS.md`).
- every join matches at most one row: on a key unique before gold, or on a condition a staging or `ref_` test keeps to one match. That is the model's code, checked when it is written, not by a data test.

### 4.2 Build and test loads through gold

- `setup_warehouse` as in step 2.6. Done when it succeeds, the gold tables exist and their keys are there.
- test loads as in step 2.7, read in gold this time:
  - the good example: its rows in gold, rounded as the design says.
  - the business key sent again: the row replaced in gold too.
  - each range's ends: inside the range in gold too, after rounding.
  - gold's keys there after each load.

## Phase 5: Readers

What reads the new gold models from outside the dataset. Gate: the domain expert finds in the sheets and reports on dev what the form says they need, and the same numbers as the report they replace, if there is one.

### 5.1 The gold models it changes

- each existing gold model that takes a column from the new dataset: check what reads it first, `dbt ls --select <model>+ --resource-type exposure`, and compare it before and after on dev (`except all` both ways) for the columns it already had.
- what it shows when only one of its datasets has rows, on an empty dev warehouse (`reset_database`) with a load of the new dataset alone: a spine or an inner join on the other dataset hides the new rows.

### 5.2 Exposures and readers

- A new reader outside dbt: an exposure in `models/exposures.yml`, in the same change. A changed column of an exposure: the reader changed with it.
- The gold tables in Excel or Power BI against dev's catalog: Excel through the Databricks ODBC driver's data source, Power BI Desktop through its Databricks connector (`databricks/README.md`, step 7).

## Phase 6: Release

### 6.1 Docs

- `docs/GLOSSARY.md`: the terms (step 1.3), checked against what was built.
- `CLAUDE.md`, Data rules: only a rule of the dataset that holds across the pipeline.
- `docs/REMINDERS.md`: what was parked on the way.
- The dataset's doc: its status done, its log emptied into this guide.

### 6.2 Commit, merge, release

- Commit (the skill `git-commit`), then `git-merge-feature` into `dev`, and `git-release-to-prod` (`docs/GIT_STANDARDS.md`).
- Pushing the release's tag starts GitHub's deploy of prod (`.github/workflows/deploy.yml`), which waits for the owner's approval: the bundle from the tag (the new landing volume, the jobs, the dbt project and the web apps), then `setup_warehouse` (the new bronze table, the new models and the web apps' grants), then the web apps' new code.

### 6.3 First load on prod

The first real file in `/Volumes/prod/prod_landing/<dataset>/`, or the first Submit from prod's web app, then a run of prod's `load_dataset` (a Submit starts it itself), and its state in `ctl_loads__current`. Do it with the domain expert, and agree from when the old way of working stops.

## Not covered yet

To work out when a dataset needs it, then added here:
- **A file that is not a csv**, such as Excel (`docs/REMINDERS.md`, Source 2 and 3): another `read_files` format in `databricks/src/load_dataset/ingest/s2_read_delivery/sql/read_file_rows.sql`, and a way for `load_dataset` to pick it: today every file is read as csv.
- **A delivery other than the landing volume or a draft**, such as an API: another source of `ingest`, a module next to `file.py` and `lakebase.py` (`databricks/src/load_dataset/ingest/s2_read_delivery/`), its name in the job's `source`.
- **A source whose faults are fixed in staging**, not refused (`docs/REMINDERS.md`, Source 2 and 3).
- **Changing a dataset already in prod**: a column added or renamed (bronze is `IF NOT EXISTS`, silver has `on_schema_change: fail` and `full_refresh: false`), a new business key.
