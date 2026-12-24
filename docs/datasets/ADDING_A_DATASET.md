# Adding a dataset

How a new dataset gets into the warehouse: from the first sample file to its first load in prod. A new source is added one dataset at a time: each kind of file it sends is a dataset (`docs/GLOSSARY.md`).

Written from the two datasets there were, traced through the repo on 2026-12-08:
- `plants_batches`: a csv a person keeps, one row per plants batch, published as a dimension.
- `journal_entries`: a walk the drip and drain web app writes, one row per reading, published as a fact (a csv until 2026-12-21).

Followed once, for `grosens_readings` (2026-12-09, `docs/datasets/GROSENS_READINGS.md`), which gave it its phases. Each time it is followed, it is corrected where it turned out wrong (see [Corrections](#corrections)).

## How it runs

**Design every layer first, then build them in order.** The layers depend on each other both ways:
- gold's precision limits staging's ranges: a value staging accepts must not round to one it refuses (GroSens: `0.001` passed above 0, then showed as `0.00` in gold).
- a web app built before bronze needs a column list of its own, switched to bronze's later.

So phase 1 answers every question, gold's and the readers' included, and the phases after it build bronze to silver, then the web app, then gold, then what reads gold.

**A phase runs from your go to its gate.** Your go at the start of a phase is the OK for every change its steps name, code included. Claude stops earlier only for a decision the dataset's doc does not hold, or a change outside the phase's steps (GroSens: the `webapps` bind in `docker/compose.yaml`). At the gate: a report, then what only you can judge. The next phase waits for your go.

**At each gate:**
- the dataset's doc brought up to date: its spec as it now holds, its status, its decisions.
- what the phase showed about this guide moved from the doc's log into the guide, with an entry under [Corrections](#corrections), not left for the end.

## Who does what

- **You**: what only you know or decide (what the data means, its rules, what gold shows and to whom), what runs on Windows (the setup scripts, Excel, Power BI), anything on prod, and every commit, merge and release.
- **The person who knows the data**, if not you: answers the form with you.
- **Claude**: in the dev container, on a `feature-*` branch: the code and the docs, the bundle's deploys to dev, the job runs on dev, and reading their results.

| Phase | Steps | Gate: what you judge |
|---|---|---|
| [1. Design](#phase-1-design) | the form, names and glossary, branch | the form: every layer, every rule, every message |
| [2. Bronze to silver](#phase-2-bronze-to-silver) | bronze, landing volume, reference data, staging, silver, build, test loads, odd input | each test load's outcome, each message |
| [3. Web app](#phase-3-web-app) (a dataset a web app writes) | the shared code, the app against bronze, its tests | the page, a real Submit on dev |
| [4. Gold](#phase-4-gold) | the dataset's own gold models, build, test loads through gold | the gold tables |
| [5. Readers](#phase-5-readers) | the gold models it changes, exposures, Excel, Power BI | your sheets and reports on dev |
| [6. Release](#phase-6-release) | docs, commit, merge, release, first load on prod | the first load on prod |

## The dataset's doc

`docs/datasets/<DATASET>.md` (such as `docs/datasets/GROSENS_READINGS.md`): a copy of the empty form, `docs/datasets/BUILD_A_DATASET_FORM.md`, filled in phase 1 and kept up to date. Tracked by git, unlike `.scratch/`. Its parts:
- **the form's answers**: the spec as it holds now. A changed answer is rewritten in place; the old one goes to the decisions.
- **status**: one line per phase, with its date.
- **decisions**: dated, with the options rejected and who decided.
- **log**: per session, what went unexpectedly and what this guide could say. Emptied into the guide at each gate.

## Phase 1: Design

Everything after this phase follows from the answers. Gate: the form complete, every layer designed, every rule with its message.

### 1.1 The form

Claude copies the form to `docs/datasets/<DATASET>.md`, fills in what the samples show (the columns, their apparent types, example values), and asks the rest. You go through it with the person who knows the data. What the form asks, and why:

#### The file

- **Samples**: one good file and, if there are any, real bad ones: they show what goes wrong in practice. Put them in dev's landing volume (step 2.2), outside git.
- **Who writes it**. This decides how strict staging is:
  - a program of ours (`journal_entries`, the web app): anything off is an upstream fault, refused. Only what our own format needs is mapped (`spot` to relative position).
  - a person (`plants_batches`): only what is unambiguous is mapped (`PP000366` to `PP-000366`, `dd/mm/yyyy` to ISO), anything else refused and fixed in the file.
  - a program that is not ours and cannot be fixed at its end: fixed in staging with code instead of refused. Not built yet (see [Not covered yet](#not-covered-yet)).
- **Format** (a file): a csv with a header row, `,` as delimiter, UTF-8, `"` as quote (`databricks/src/load_dataset/ingest/s2_read_delivery/file.py`). Anything else is not covered yet.
- **How it arrives**: a person drops it in the dataset's landing volume and starts `load_dataset` by hand (`plants_batches`), or a web app keeps it as a draft in its own database and its Submit starts the load, which reads the draft's table (`journal_entries`).
- **How often and how big**: files per day or month, rows per file.

#### The content

- **Grain**: what one row is (a plants batch; a reading at one position at one time), in each layer when it changes (GroSens: per submission in bronze, per day in silver).
- **Each column**: what it means, its type (`string`, `int`, `decimal`, `date`, `timestamp`, `boolean`), its unit, its allowed values or range, whether it may be empty, and its precision in gold, next to its range: the range's ends, rounded to gold's precision, must stay inside the range.
- **Dates and times**: the format as sent. A time must carry an unambiguous zone (`Z`, an offset such as `+01:00`, or a name such as `Europe/Amsterdam`): one without, or with an abbreviation such as `CST`, is refused, never assumed Amsterdam's (CLAUDE.md, Data rules). If the source cannot send one, that is a decision to take with the owner. Which day counts: for a datetime, the day as the source wrote it, `local_date`.
- **Empty and `n.a`**: what each means, and where each is allowed. Both become null. So does a value that cannot be cast, without a word where null is allowed (`docs/REMINDERS.md`): the writer refuses it, until staging does.
- **Decimal separator**: `.` is the only one staging reads.
- **Business key**: the columns that identify one real-world thing, and what happens when it arrives again (the newest replaces the older one, with a warning). It can be columns staging derives (`journal_entries`: `local_date`, `absolute_position`), not only columns the file sends.
- **Rules across columns**: dates in order (`date_flower_end` after `date_flower_start`), a column required only when another says so (`reading_status`), two values both or neither (GroSens' min and max).
- **Rules on the file**: how many rows (`journal_entries` exactly 40, `plants_batches` at least one), other columns unique together, date ranges that must not overlap (one plants batch per room at a time: flowering dates that overlap or touch are refused).
- **Links**: to reference data (rooms, devices, positions) or to another dataset.
- **Mapping or refusing**: which odd values staging maps, and which it refuses.
- **The rules, one row each**: the rule, its data test, its message, and a bad value that breaks it. Steps 2.4 and 2.7 are written from this table.

#### The web app (a dataset a web app writes)

- What one screen shows, and what one Submit sends (the draft: a walk, a day).
- What the app maps without a word (GroSens: `,` to `.`), and what it does with a keystroke it refuses.
- **The row's status, `reading_status`**: every dataset a web app writes has one, the first column of its own bronze table, so the first of its draft's values (CLAUDE.md, Data rules). The draft holds every row of what one Submit sends from the start, each `in_progress` until it is done, and Submit sends no `in_progress` row (`.scratch/webapps-shared-code/01_csv_base_class.md`). Decided per dataset, with you:
  - its values besides `in_progress`, `measured` and `skipped` (journal entries: `unreliable`), and what makes a row each.
  - what each requires of the other columns (skipped: no values), each a rule of the rules table, with `reading_status` `measured` or `skipped` and the others.
  - what the app does before Submit with a row still `in_progress` (GroSens: skipped), or whether Submit waits for none (journal entries: Review waits for a complete walk).
- What the app sets itself (`date_time`, `reading_status`), and to what precision.
- Which day a submission belongs to, and what a second Submit of it replaces.

#### The output

- **Readers**: who reads it and how (Excel, Power BI, an app, OpenMetadata).
- **Gold**: a dimension (it describes a thing: `dim_plants_batches`) or a fact (it records what happened: `fct_journal_entries`), and which rows reach it. A web app's: every row, skipped included, with `reading_status` (journal entries, GroSens).
- **Precision in gold**: times truncated, decimals rounded (`journal_entries`: to the second, `decimal(4,2)`). Silver keeps 2 decimals already, as staging's decimals are `decimal(10,2)`: a dataset that needs more revisits that choice.
- **Existing gold models it changes**: as `plants_batches` gives `fct_journal_entries` its `pp_number`, as GroSens fills the daily sheet's placeholders. For each: what it shows when only one of its datasets has rows.
- **Messages**: who fixes a refused file, and the words they know: each data test's `description` is what they read.

### 1.2 Names and glossary

- The dataset's name: plural, snake case, the same everywhere (`docs/CODING_STANDARDS.md`, Naming). It gives `brnz_`, `stg_`, `slvr_` and the gold models their names, the `dataset` parameter of the job `load_dataset`, and a web app's folder and url.
- `docs/GLOSSARY.md`: the dataset's terms, with what to avoid, in a section of its own (`### Plants batches`).

### 1.3 Feature branch

`feature-<name>` from `dev` (`docs/GIT_STANDARDS.md`, the skill `git-create-feature`), or the branch you name (GroSens: `feature-1-2-0`). On `main` or prod, nothing touches the database.

## Phase 2: Bronze to silver

The dataset loadable on dev from a file, before any code writes one. Gate: each test load as expected, and you judge each message: does it tell the person who sent the file what to fix?

### 2.1 Bronze table

Bronze is the file as sent, not the model: one column per header name.

- `databricks/src/setup_warehouse/create_tables/create_tables.sql`: `CREATE TABLE IF NOT EXISTS IDENTIFIER(:schema_prefix || '_bronze.brnz_<dataset>')`, with:
  - the load metadata columns first, `row_id` and `load_id`, as the other bronze tables declare them.
  - one `STRING` column per header name, spelled as the file spells it: `ingest` refuses a header that is not these columns, each once, in any order. A row number, when the source sends one, is one of them.
  - `TBLPROPERTIES ('delta.appendOnly' = 'true')`.
  - a column staging derives is not here (`journal_entries`' `absolute_position`, `local_date`), a column staging drops is (`room`, `bench`, `spot`).
- `data_build_tool/models/sources.yml`: the table, with a description (what the file is, one row per what).
- Applied to dev by the job `setup_warehouse`, its task `create_tables` (2.6).
- `IF NOT EXISTS` never changes a table that exists. While the header is still being settled on dev, a changed column list needs the table dropped by hand on dev first, with its test rows (append-only allows a `DROP TABLE`). Once the table is in prod, changing it is an `ALTER TABLE` next to the create, not covered yet.

No list names the datasets: `ingest` refuses one without a bronze table, so `load_dataset` takes the new one once its table exists, and its `audit` needs the staging model (2.4).

### 2.2 Landing volume

Where the files are dropped: a volume named after the dataset, `/Volumes/<catalog>/<catalog>_landing/<dataset>/`, in each environment's catalog. A file stays there, loaded or refused. A web app writes no file there: its Submit loads the walk's table (3.2). Its volume still takes the step's test files and files put there by hand.

- `databricks/resources/warehouse.volumes.yml`: the volume, under `volumes`, as `plants_batches`' is. Then a deploy from the dev container (`databricks/README.md`, step 3): `dev` now, `prod` with the release.
- A file gets there through the workspace's UI (Catalog, the volume, Upload to this volume) or from the dev container: `databricks fs cp <file> dbfs:/Volumes/dev/dev_landing/<dataset>/<file>`.
- A file's load has `source=file`, and its `source_name` is the file's name alone. `ingest` refuses a name with a `/`, a `\`, a glob character (`* ? [ ] { }`), or one that starts with `_` or `.`, which Databricks reads as an empty file.

### 2.3 Reference data

Only when a column must be one of a list (a room, a device), and only for a list that does not exist yet. Reuse an existing `ref_` when it fits: `plants_batches` checks against `ref_rooms`, `journal_entries` against `ref_devices` and `ref_absolute_positions`.

- `data_build_tool/seeds/seed_<name>.csv` and `seed_<name>.yml`: plain data, and every column's type (`column_types`), the types gold has; no data tests, they are on its `ref_` (`docs/CODING_STANDARDS.md`).
- `models/ref/ref_<name>.sql` and `.yml`: a view of the seed (or of several combined), with every data test of the reference data.
- `models/gold/dim_<name>.sql` and `.yml`: a table selecting from its `ref_`, with its contract and primary key.
- Only part of a list (the flowering rooms) is a `relationships_where_with_context` test with a `to_condition` in step 2.4, not a view of its own.

### 2.4 Staging

The only code written for one source. `docs/CODING_STANDARDS.md` (Naming) holds the rules; the existing models show them.

`models/staging/stg_<dataset>.sql`, CTEs in this order:
- a comment at the top: who writes the file, what is mapped, and that anything else fails a data test.
- `select_load`: `{{ select_staging_input(source("bronze", "brnz_<dataset>")) }}`: the load the job names, or a web app's draft when it checks it (`macros/select_staging_input.sql`).
- `nullify_empty`: every column, `nullif(<column>, '')`; free text `nullif(trim(<column>), '')`.
- one CTE per mapping, named with a verb, with a comment saying why: `normalize_pp_number`, `reorder_dates` (`plants_batches`); `map_relative_position`, `assign_absolute_position` (`journal_entries`).
- a datetime: `assign_local_date`, the first 10 characters of the text, before the cast (`journal_entries`). The cast itself needs a zone that cannot be misread (`macros/cast_select.sql`).
- a `dd/mm/yyyy` date: reordered to ISO before the cast, as `reorder_dates`. `docs/REMINDERS.md` says this becomes a macro when a second dataset needs it: decide then.
- last: `{{ cast_select("<last cte>") }}`, which keeps only the yml's columns, cast to their types.

`models/staging/stg_<dataset>.yml`: every column the model returns, which can differ from bronze's, each with its `data_type` (`string`, `int`, `date`, `timestamp`), and every decimal `decimal(10,2)`: a bare `decimal` or `numeric` is `decimal(10,0)` on Databricks, whole numbers, and a value with more decimals is rounded before the data tests see it, so a range's end is judged rounded (`10.004` passes "between 0 and 10"). The contract is enforced, so the build fails on a column left out. Then the data tests of the form's rules table, each with `config.meta.description`, the message the sender reads: on a draft at Submit for a web app's dataset, so it says `there must be 40 journal entries`, never `the file`:
- on the model:
  - the row count: `dbt_expectations.expect_table_row_count_to_equal` or `_to_be_between`.
  - `unique_business_key_in_load_and_silver` and `warn_overwritten_rows`, which read the key from silver's yml (step 2.5). The key's fields are written in the description too: change both together.
  - other columns unique together: `unique_columns_in_load_and_silver`.
  - date ranges that must not overlap: `non_overlapping_dates_in_load_and_silver`.
  - rules across columns: `elementary.expression_is_true_with_context` (with a `where:` when the rule holds for some rows only), `elementary.expect_column_pair_values_A_to_be_greater_than_B_with_context`. A rule on the model names its columns only in its expression, so a web app shows its failure on the row, on no cell (journal entries' and GroSens' skipped rows): a rule that must point at a cell is a column test.
- on each column:
  - `unique_with_context` on `row_id` (`tests/generic/`), as on every staging model: ingest gives it, so a duplicate is the pipeline's bug, never the file's. Not Elementary's unique test, which cannot compile on the `ephemeral` staging of a draft's check.
  - `elementary.not_null_with_context` on every required column. A value that cannot be cast is null too, so its message names both: `ml is missing or not a whole number`.
  - a format: `elementary.expect_column_values_to_match_regex_with_context`.
  - a range: `dbt_utils.accepted_range`. Its `inclusive` is for both ends: a range open at one end only is two tests, two messages.
  - a link: `elementary.relationships_with_context` or `relationships_where_with_context` (`tests/generic/`).
- a rule on two columns, tested so the failure names the cell (a web app highlights it):
  - both or neither: a `not_null` on each, with `where: "<other> is not null"`, not one expression on the model. It also refuses a value that cannot be cast while its pair is there (GroSens' `ec_min`, `ec_max`).
  - one at most the other: `expect_column_pair_values_A_to_be_greater_than_B_with_context` with `or_equal`, both cells named.
- only tests that return whole rows, so a failure has its `row_id` and its place in the file (`docs/REMINDERS.md`, Observability).
- a threshold is written in its test and in the test's message (`< 300` on journal entries' `ml`). It is a var in `dbt_project.yml`, named and commented, only when several files use it or it is expected to change.
- no `: ` in a description: yml reads it as a mapping and the parse fails. Rephrase (parentheses) or quote it.

### 2.5 Silver

- `models/silver/slvr_<dataset>.sql`: one line, `select * from {{ ref("stg_<dataset>") }}  -- noqa: AM04`, with the same three comment lines as the others.
- `models/silver/slvr_<dataset>.yml`: descriptions, no types or tests, and `config.unique_key`, the business key, declared only here. `merge` replaces a row by it; Databricks has no index.

### 2.6 Build on dev

- `dbt parse`. `dbt lint --select <models>` runs, but with its default rules, some against the coding standards (ordinal `group by`): read it for real faults only, until its rules are set.
- No `load_dataset` run queued or running, then a deploy, as the jobs run the deployed copy, and a run of `setup_warehouse`: it creates the staging view, silver and gold empty, and rebuilds the rest of gold from silver. A `dbt build` by hand is unsupported.

  ```bash
  cd /usr/app/databricks
  databricks jobs list-runs --active-only     # no run of load_dataset
  databricks bundle deploy -t dev
  databricks bundle run -t dev setup_warehouse
  ```

- Done when the run succeeds and `bronze.stg_<dataset>` and `silver.slvr_<dataset>` exist, empty.

### 2.7 Test loads on dev

One load at a time, each a file in `/Volumes/dev/dev_landing/<dataset>/`. The files are written by a script from the good sample, one bad value per row of the form's rules table, and a loop runs each load and waits for it. Both live in the scratchpad until tests are allowed (`docs/REMINDERS.md`, the test helpers).

```bash
cd /usr/app/databricks
databricks bundle run -t dev load_dataset --params dataset=<dataset>,source=file,source_name=<file>.csv,allow_overwrite=false
```

| File | Expected | Where to look |
|---|---|---|
| the good sample | `published`, its rows in silver | `ctl_loads__current`, the tables |
| the same file again | `refused_at_ingest`, loaded before | the `ingest` task's log |
| a header with a column missing, extra or misspelled | `refused_at_ingest`, the header | the `ingest` task's log |
| the header only | `refused`, the row count | the `audit` task's log |
| one bad value per row of the form's rules table | `refused`, each failing test and its row count | the `audit` task's log |
| a row whose business key is already in silver, `allow_overwrite=false` | `refused`, `warn_overwritten_rows` | the `audit` task's log |
| the same, `allow_overwrite=true` | `published`, the row replaced, with a warning | the `audit` task's log |
| the real bad files from intake | `refused`, for the reasons expected | the task logs |

```sql
select load_id, dataset, state, recorded_at from dev.dev_control.ctl_loads__current order by recorded_at desc limit 5;
```

A failing test's rows: its compiled SQL, from the `audit` task's log or `dbt compile`, run in the SQL editor with the load's `load_id` in place of the var.

Each test load stays in dev's bronze (append only). `reset_database` (dev only) empties dev's warehouse afterwards, if you want it clean.

### 2.8 Odd input

The rules table tests what was thought of; this tries what was not, as a person or a careless writer would send it. Each value in a file of its own or one per row, each outcome written in the dataset's log:
- each range's ends, just inside and just outside, and with more decimals than gold keeps.
- digits of other scripts (`３`, `٤٥`), a lone separator (`.`), `1e5`, `-1`, `00045`, a leading or trailing space, markup (`<b>5</b>`).
- each of these in a column that may be empty, alone and with its pair empty: where it passes as null, the writer must refuse it (`docs/REMINDERS.md`).

A value that passes and should not: a new rule in the form, its test, and its row in step 2.7's table.

## Phase 3: Web app

Only for a dataset a web app writes, as `journal_entries` by the drip and drain web app. Built on phase 2: bronze gives the app its columns, staging makes a Submit on dev a real load. Gate: you try the page, a Submit on dev with a bad value is stopped by the check, its failures on the right cells and nothing sent, and once corrected its load ends `published` in Databricks.

The folders and their rules are in `docs/CODING_STANDARDS.md` (Web apps), NiceGUI's own in `docs/NICEGUI_STANDARDS.md`; the paths below are from `python/src`.

### 3.1 The shared code

Anything of an existing app the new one needs moves to `_shared/` first, as a step of its own, planned with what it drags along (GroSens: moving the load dialog split journal entries' `Submission` in two). The app's behaviour stays unchanged, checked before the new app starts.

### 3.2 The app against bronze

- the web app's own folder, `<dataset>/`, named after its dataset: a new web app is a new folder with its `web_app.py`, which the server finds (`_shared/main.py`).
- the draft class names its dataset, `DATASET` (`journal_entries/core/journal_entry/journal_entry_draft.py`), and its row class (`journal_entries/core/journal_entry/journal_entry.py`) declares the walk's columns, one field per column of the bronze table, in its order (`Draft.get_columns`). A row class that drifts from bronze is caught by the load: ingest refuses columns that are not bronze's, and the page shows why.
- its bronze table (2.1) has `reading_status` first, as every web app's dataset (`create_tables.sql`), and no `record_index`: that is the draft's table's key, the row's place in the draft, which staging reads as a draft row's `row_id` when the web app checks the draft at Submit, so the grid finds the failing row.
- one table per draft in the web apps' database, its latest version, a row written on every edit (`_shared/core/draft.py`, `_shared/core/lakebase/draft_rows.py`): a schema named after the dataset, a table per draft, named after it, `record_index` (the key), then bronze's columns, every one text, and the app's grants, all in `databricks/src/setup_warehouse/create_webapps_tables/sql/create_webapps_tables.sql`; then a deploy and `setup_warehouse`. Unity Catalog sees the new table in the catalog `webapps_<catalog>` at once, nothing to grant there. Submit makes the rows ready (`prepare_for_submit`), checks the draft with the dataset's own staging tests, asks whether to overwrite only when rows of silver would be replaced, and starts the load with `source=lakebase` and the draft's name; the rows stay (`docs/CODING_STANDARDS.md`, Drafts and the web apps' database).
- the check at Submit: every test of `stg_<dataset>`, as `setup_warehouse` compiled them, run in one query on the draft's rows, sent with it as JSON (`_shared/core/warehouse/draft_check/draft_check.py`), its failures shown row by row and field by field: nothing to write for a new dataset, its staging and yml are the check. After its first deploy and `setup_warehouse`, the web apps run again, to read its checks.
- the load is a run of the job `load_dataset`, started through the Jobs API (`_shared/core/submission.py`), and never read by the web app: a draft that passed its check is assumed published, and the user's part ends there.
- what the app reuses:
  - `Draft.open` (`_shared/core/draft.py`): the draft made new or kept as a page opens. `submission.py` (`_shared/core/`): the load started with the answer to the question. Only the day of the last Submit is kept, in `webapps.drafts_metadata`.
  - in `_shared/ui/`: `SubmitFlow` (`submit_flow.py`, the check, the question, the submit dialog and the report box of every Submit), `FailureTooltip`, `StatusBar`, `ConfirmDialog`. The dialog ends at Submitted once the load has started; a second tab on the same draft is not guarded (`docs/CODING_STANDARDS.md`, One tab per draft).
- what the app writes itself (GroSens' in `grosens_readings/`):
  - its draft class, `core/<dataset>_draft.py`: `DATASET`, its keys, the rows, how they are made ready for Submit.
  - its grid or form: the shared `DraftGrid` (`_shared/ui/`), with what a cell takes and how it is written (`read_cell_input`). A row's grid row id is its place in the draft, AG Grid's own, the same as its `record_index`.

### 3.3 Its tests on dev

- the page and its edits, in Chrome on dev (`localhost:8080`, the `webapps` container, once it runs the new code), then on the Databricks App, once the bundle is deployed and the app is run again (`databricks/README.md`, step 6).
- a real Submit on dev: one stopped by the check, its failures shown on the cells and no run started, then the same draft corrected and `published`.
- step 2.8's odd input, typed at the page: what the app refuses at the keystroke, and what it lets through to staging.

## Phase 4: Gold

The dataset's own gold models, from its silver. Gate: you look at the gold tables on dev.

### 4.1 The gold models

- `models/gold/dim_<dataset>` or `fct_<dataset>`, `.sql` and `.yml`:
  - the sql: import CTEs, one per `ref()`, then one CTE per step, left joined back on `row_id` (`docs/CODING_STANDARDS.md`, SQL style). Joins to the dims are left joins: a seed changed after the load must not drop the row.
  - the precision of the dataset reduced here, not earlier: `date_trunc('SECOND', ...)`, `::decimal(4, 2)` (rounded half away from zero).
  - a day is `local_date`, never a timestamp's: on Databricks that is UTC's day. Today is `cast(convert_timezone('{{ var("timezone") }}', current_timestamp()) as date)`, never `current_date()`, also UTC's.
  - a pivot (`dbt_utils.pivot`) aggregates with `max`, not `any_value`: Databricks' `any_value` keeps nulls, and every other value's row is null in the pivot's `case`.
  - the yml: every column with its `data_type` (sized types allowed here), a description, `constraints:` with a `primary_key` on the business key (its columns `not_null`) and a `foreign_key` to each dim, each foreign key column with an `elementary.relationships_with_context` test to its dim, gold's only data tests (`docs/CODING_STANDARDS.md`).
  - every join matches at most one row: on a key unique before gold, or on a condition a staging or `ref_` test keeps to one match. That is the model's code, checked when it is written, not by a data test.

### 4.2 Build and test loads through gold

- `setup_warehouse` as in step 2.6. Done when it succeeds, the gold tables exist and their keys are there.
- test loads as in step 2.7, read in gold this time:
  - the good sample: its rows in gold, rounded as the form says.
  - the business key sent again: the row replaced in gold too, a row emptied gone from gold if gold drops empty rows.
  - each range's ends: inside the range in gold too, after rounding.
  - gold's keys there after each load.

## Phase 5: Readers

What reads the new gold models from outside the dataset. Gate: your sheets and reports on dev show what they should.

### 5.1 The gold models it changes

- each existing gold model that takes a column from the new dataset (GroSens: the daily sheet's placeholders): check what reads it first, `dbt ls --select +exposure:<name>`, and compare it before and after on dev (`except all` both ways) for the columns it already had.
- what it shows when only one of its datasets has rows, on an empty dev warehouse (`reset_database`) with a load of the new dataset alone: a spine or an inner join on the other dataset hides the new rows (GroSens: the daily sheet's date spine started at the first journal entry).

### 5.2 Exposures and readers

- A new reader outside dbt: an exposure in `models/exposures.yml`, in the same change. A changed column of an exposure: the reader changed with it, by you.
- The gold tables in Excel or Power BI against dev's catalog: Excel through the Databricks ODBC driver's data source, Power BI Desktop through its Databricks connector (`docs/DATABRICKS_ROADMAP.md`, Phase 7).

## Phase 6: Release

### 6.1 Docs

- `docs/GLOSSARY.md`: the terms (step 1.2), checked against what was built.
- `CLAUDE.md`, Data rules: a rule of the dataset that holds across the pipeline, as journal entries' business key, `n.a` and gold precision are there. Your OK first.
- `docs/REMINDERS.md`: what was parked on the way.
- The dataset's doc: its status done, its log emptied into this guide.

### 6.2 Commit, merge, release

- Commits only when you ask (the skill `git-commit`), then `git-merge-feature` into `dev`, and `git-release-to-prod` (`docs/GIT_STANDARDS.md`).
- Pushing the release's tag starts GitHub's deploy of prod (`.github/workflows/deploy.yml`), which waits for your approval: the bundle from the tag (the new landing volume, the jobs, the dbt project and the web apps), then `setup_warehouse` (the new bronze table, the new models and the web apps' grants), then the web apps' new code.
- Claude does not touch prod.

### 6.3 First load on prod

The first real file in `/Volumes/prod/prod_landing/<dataset>/` (or the first Submit from prod's web app, once the owner has registered prod's web apps' database as the catalog `webapps_prod`, `databricks/README.md`), then a run of prod's `load_dataset`, and its state in `ctl_loads__current`.

## Not covered yet

To work out when a dataset needs it, then added here:
- **A file that is not a csv**, such as Excel (`docs/REMINDERS.md`, Source 2): another `read_files` format in `databricks/src/load_dataset/ingest/s2_read_delivery/sql/read_file_rows.sql`, and a way for `load_dataset` to pick it: today every dataset is read as csv.
- **A delivery other than the landing volume or a draft**, such as an API: another source of `ingest`, a module next to `file.py` and `lakebase.py` (`databricks/src/load_dataset/ingest/s2_read_delivery/`), its name in the job's `source`. Its rows' order is the source's: a row number, when it has one, is a column it sends.
- **A source whose faults are fixed in staging**, not refused (`docs/REMINDERS.md`, Source 3).
- **Changing a dataset already in prod**: a column added or renamed (bronze is `IF NOT EXISTS`, silver has `on_schema_change: fail` and `full_refresh: false`), a new business key (journal entries' on 2026-12-08). A deleted or renamed model leaves its relation behind (`docs/REMINDERS.md`).

## Corrections

What following this guide changed, newest first: the date, the dataset, the step, what was wrong.

- 2026-12-23, `journal_entries` and `grosens_readings`, steps 2.4 and 3: a refused load sent its failures back to the web app, and the tests' messages said `this file`. Now Submit checks the draft with staging's own tests and sends nothing when one fails, and a web app's dataset words its messages for a draft as for a file.
- 2026-12-21, no dataset, steps 1.1, 2.2, 2.7, 3.2 and 6.3: a web app's Submit wrote a csv to the landing volume, the load's parameter was `landing_file_name`, and a business key already in silver was replaced with a warning. Now a walk is a table in the web apps' database, read by the load through Unity Catalog (`source`, `source_name`), and a row already in silver refuses the load unless it allows overwrites (`allow_overwrite`).
- 2026-12-20, no dataset, steps 2.1, 2.4, 2.6, 2.7, 3.2, 6.2 and 6.3: Airflow is gone. The loads and the setup are jobs of the bundle, which run its deployed copy, so a deploy comes before each run that needs a change.
- 2026-12-14, `journal_entries` and `grosens_readings` on Databricks, steps 1.1, 2.4, 2.5, 2.6 and 4.1: Postgres' types and tools. Staging's types are Databricks' (`string`, `int`, `timestamp`), its decimals `decimal(10,2)`, as a bare `numeric` rounded `1.5` to `2`; silver has no index; `dbt lint` replaces `sqlfluff`; in gold, today in the timezone var and `max` in a pivot, as `any_value` on Databricks gave a daily sheet with readings missing.
- 2026-12-10, `grosens_readings`, steps 1.1 (The web app, The output): GroSens had no row status, and an empty row stood for a side not read. Now every dataset a web app writes has `reading_status`, decided with you in phase 1, and its skipped rows reach gold.
- 2026-12-09, `grosens_readings`, steps 2.4, 2.6, 2.7 and 3.2: what building it showed, folded in from its log: `accepted_range`'s `inclusive`, the tests of a pair of columns, no `: ` in a description, the staging models' sqlfluff findings, the test files' script, what a web app reuses and writes itself.
- 2026-12-09, `grosens_readings`, steps 2.2 and 3.2: the `webapps` container mounted one folder per dataset, so a new dataset needed a bind in `docker/compose.yaml` before its first Submit. Now it mounts the whole user files folder (the user's choice): a new dataset changes nothing in compose.
- 2026-12-09, `grosens_readings`, the whole guide: 15 steps in a row, the web app beside them, one step at a time. The web app came before bronze (a column list of its own, switched later, and no Submit to test against), gold's rounding contradicted staging's ranges (`0.001` passed, `0.00` in gold), and the daily sheet hid the new rows without journal entries. Now six phases, each from your go to a gate: every layer designed first, then built bronze to silver, web app, gold, readers; a step of odd input (2.8) and a check of the gold models it changes (5.1).
- 2026-12-09, `grosens_readings`, step 1: the intake answers went to `.scratch/<dataset>/spec.md`, which git ignores. A dataset's decisions now go into `docs/datasets/<DATASET>.md` (the user's choice).
