# The web apps and the warehouse: who judges the data

Decided (D44, 2026-12-23). The sections up to "How it is built" are the architecture: how the web apps and the warehouse divide the work. The last section is the plan.

## The problem

The warehouse was built for sources we own: a bad delivery is refused and fixed where it came from. Today the web apps learn that only after a load, about two minutes after Submit, through machinery that exists only to carry the failures back to the user.

The usual approach is the other way round. A source is checked where it is entered, and the warehouse takes what arrives and checks it again as a safety net. Its rules are written once, in the warehouse.

## The idea

At Submit, the web apps ask the warehouse to judge the draft, using the warehouse's own rules, on its own SQL engine, before anything is sent. Only a draft that passes becomes a load.

The probe of 2026-12-23 showed it is possible: one query on the SQL warehouse read a walk from the web apps' database together with the warehouse's rooms and silver, in about 2 s, or 9 s when the warehouse was stopped.

## Two systems, one set of rules

```mermaid
flowchart LR
    subgraph W["Web apps"]
        D["Drafts"]
        U["The user"]
    end
    subgraph DW["Warehouse"]
        R["The rules<br/>staging and its tests"]
        L["Loads<br/>bronze, silver, gold"]
    end
    U -- "types" --> D
    D -- "1. judge this draft" --> R
    R -- "failures, row by row" --> U
    D -- "2. send, once it passes" --> L
    R -. "judge every load again" .-> L
```

- **The warehouse owns the rules.** They are written once, in the warehouse, and judge both a draft and a load.
- **The web apps own the drafts and the conversation with the user.** They ask for a judgement and show it. They hold no rules of their own.
This gives two loops that share only the rules. The feedback loop advises the user before anything is sent. The load loop decides what reaches silver. They run separately, so neither waits for the other, but they judge with the same rules, so a draft that passes at Submit passes its load.

```mermaid
flowchart LR
    subgraph F["Feedback loop: advises"]
        D["Draft"] --> J1["judge"] --> U["failures to the user"]
    end
    subgraph L["Load loop: decides"]
        S["Sent delivery"] --> J2["judge"] --> P["publish or refuse"]
    end
    R["The rules<br/>staging + tests"] -.-> J1
    R -.-> J2
```

- **The warehouse does not care who asks.** It treats a web app as one source among others. What it receives has already passed, so a refused load means a bug or a race, not something a user should fix.

## Submit, step by step

```mermaid
sequenceDiagram
    actor User
    participant App as Web app
    participant SQL as Warehouse rules
    participant Load as Load
    User->>App: Submit
    App->>SQL: judge the draft
    alt failures
        SQL-->>App: which rows, which fields, why
        App-->>User: corrected on the spot, nothing sent
    else passes
        App->>Load: send
        Load->>SQL: judge the load again
        Load-->>Load: publish
        App-->>User: done, no waiting
    end
```

## What changes

| | Today | Proposed |
|---|---|---|
| The user learns of a mistake | after a load, about 2 min | at Submit, seconds |
| Who reads failures | the user | the user at Submit, the engineer after a load |
| A refused load means | the user must fix the source | a bug, for the engineer |
| Carrying failures from a load back to the user | needed | no longer needed |
| The rules | in the warehouse | in the warehouse, unchanged |

## Sources we don't own

An API has no app in front of it and nobody to correct it, and it never sends a corrected delivery. The same warehouse and the same rules apply. What changes is what happens when a rule fails. There are three options, chosen per dataset.

| On a failed rule | Silver is | The cost |
|---|---|---|
| **Refuse** the delivery | clean and complete, but late | nothing new arrives until our code is fixed; a bad record sent again in every delivery stops the dataset |
| **Quarantine** the record | clean but incomplete | totals in gold silently miss the records set aside |
| **Keep and flag** the record | complete, holding bad records | protects only readers who respect the flag, so gold must use it; a warning reaches us, not them |

**Probable choice: refuse, as for the sources we own.** It keeps our principle that bad data never reaches silver. Nothing is lost, because bronze keeps the delivery as it arrived. The one difference from a source we own is who fixes it: we do, in our own code, and then judge again what bronze already holds, instead of waiting for a new delivery that will never come.

```mermaid
flowchart LR
    A["API"] --> B["Bronze, as it arrived"] --> R["The rules"]
    R -- "passes" --> S["Silver"]
    R -- "fails" --> X["Refused, the engineer alerted"]
    X -. "fix our code, judge bronze again" .-> R
```

Quarantine or flagging pays off only for a dataset where being late costs more than being incomplete or unreliable.

## Settled (owner, 2026-12-23)

- **A web app's load still refuses when it fails.** After the check at Submit a failure is rare, and it means a structural mistake for the engineer to address. Refusing keeps it out of silver and gold. The user is told only that the load did not go through.
- **Elementary stays for its tests.** Its `*_with_context` tests return each failing row whole, whatever the rule, which is what lets a failure name its row. Its tables and uploads have no use left and are switched off, until a dataset chooses to flag and needs its warnings and monitoring.
- **The web apps no longer read the warehouse's control tables.** A draft that passes is assumed published: a load's end is read from its run.
- **Every Submit wakes the warehouse.** A few walks a day fit Free Edition's quota.
- **Files put in the volume by hand get no check before the load.** Only the engineer puts them there, while debugging or experimenting. A refused file is diagnosed from the load's log, which names the failing tests and how many rows failed each. Nothing extra is kept in the warehouse for it, as it is rarely needed. The file is fixed and put there again.

## How it is built

The technical plan, for the engineer. The roadmap continues here: `docs/DATABRICKS_ROADMAP.md` covered the migration from Postgres. The decision is D44 in `docs/DATABRICKS_DECISIONS.md`.

### Ground rules (owner, 2026-12-23)

- **A system, not a fix for today's datasets.** Every choice is a standard that holds for any dataset, any test and any web app, not a solution for the ones there are.
- **No hand-kept lists.** What the system needs to know about a dataset, a test or a column is derived from what is already there (the models, the tests, dbt's own artifacts), never declared a second time in a list or a `meta`.
- **A new dataset touches only its own files.** Its models, its yml, its page: nothing shared. A dataset that needs a shared list, switch or macro edited shows a gap in the system, fixed there.
- **Separation of concerns, each part isolated.** Each part owns one concern and knows the others only through what they publish.
  - The warehouse knows no client: no model, test or macro names a web app, a page or a walk, but for staging's one input switch. A new client, such as an API's extractor, changes nothing in it.
  - What only the advisory loop needs lives only there. Everything that turns a failure into something on the user's screen (the check's assembly, the rows, the columns, the lineage) is the web apps', read from artifacts the warehouse compiles for them.
- **The tools' own artifacts, never their text.** What we need from dbt or Databricks is read from what they produce (dbt's manifest and column lineage, the catalog), never by parsing SQL or YAML ourselves.
- **The check and the load from the same compile.** The web apps judge with what `setup_warehouse` compiled from the deployed project, never a copy of their own, so the two loops cannot judge with different rules.
- **Remove, never keep for compatibility.** No code, flag, column or file kept in case it is needed again: git holds it.

- **GroSens readings first, then journal entries.** One try in `dev` when GroSens readings is done, before journal entries starts; one more when journal entries is done. No other loads or trials: a load costs minutes. A probe that settles an assumption the docs leave open is fine, kept to a few. pytest, which touches no Databricks, runs as usual.
- **Remove first.** Everything that carried a load's failures back to the user goes in the first step, even if the web apps' failure display is broken until the check at Submit replaces it.
- **The API is a later feature.** Until then every dataset refuses, as today.
- **No handling of a load refused after its check passed.** The check and the load use the same rules, so the web apps assume a draft that passes is published. Only the engineer looks into a refusal.

### Step 1: remove the way back after a load

- **dbt:** the views `ctl_failures`, `ctl_failures__rows`, `ctl_failures__load` and `ctl_failures__ingest`, their yml included.
- **Elementary idle:** kept installed, for its `*_with_context` tests. Its models disabled in `dbt_project.yml` and its uploads off for every command (the `disable_*` vars `setup_warehouse.job.yml` already uses for its compile), so it builds no table and writes nothing. That its tests still compile so is settled by one `dbt compile` in the dev container.
- **`ctl_loads`:** `state_description` dropped, from the table, `ctl_loads__current`, ingest's `ctl_loads.py` and `record_outcome.sql`. Why ingest refused goes to the `ingest` task's log. `state`, `uri`, `content_hash` and `recorded_at` stay, for the loaded-before check and the engineer. The web apps no longer read `control` at all: a load's end comes from its run (the Jobs API).
- **`record_index` out of bronze:** dropped from `brnz_grosens_readings` and `brnz_journal_entries`. It stays the key of a walk's table, which is where the check at Submit reads it. `ingest_lakebase.py` leaves the walk's `record_index` out of the columns it compares with bronze, and still orders the rows by it for the content hash.
- **Dropping a column** of a Delta table needs column mapping (`delta.columnMapping.mode = 'name'`): both changes are `alter table`s next to each table's `create` in `create_tables.sql`, so that prod gets them with its next `setup_warehouse`. That this works on an append-only table is read in Databricks' docs before it is written.
- **The staging lineage's way to the view:** `ctl_failures__rows`' read of the volume `staging_lineage`, and the grants on the `ctl_failures` views. dbt's lineage itself stays, and moves to step 4's compile: the web apps read it there.
- **The web apps:** the failure feedback read from the views (`load_outcome.py`'s failures, `failures_feedback_*.py`, `sql/failures_*.sql`, the failures in `load_report_box.py`). `load_state.sql` too, and the web apps' grants on `control` and `ctl_loads__current`.
- **Docs:** CLAUDE.md, `CODING_STANDARDS.md` and `ADDING_A_DATASET.md` lose what describes the removed parts.

- **Done (2026-12-23).** Elementary's models are `+enabled: false`: with none of them in the graph, `is_elementary_enabled()` is false, so its hooks and its test materialization do nothing, without any var. Our override of the test materialization went too. Dropping a column of an append-only table, after column mapping is set, was probed in dev: it works, and `drop column if exists` runs again safely (the docs say nothing on append-only). The old `ctl_failures` views are dropped by `create_tables.sql`, as dbt never drops a removed model's view.

### Step 2: staging judges a draft (GroSens readings)

- **A second input.** The macro `is_selected_load()` becomes the input of staging as a whole: with the var `load_id`, bronze's rows of that load, as today; with the var `walk`, the walk's table in `webapps_<catalog>.<dataset>`, named by a SQL parameter, `identifier(:walk_table)`, so that one compile serves every walk. Without either, no row, as today.
- **One identity column.** A draft has no `row_id`: staging selects `record_index as row_id`. Every test that names `row_id` then runs unchanged on a draft, and a failure's `row_id` is the row on the user's screen. `row_id`'s uniqueness test runs too, and passes, the walk's key.
- **History checks on a draft.** `unique_business_key_in_load_and_silver` and `warn_overwritten_rows` compare the draft with silver. Their `latest.row_id <> replaced.row_id` holds for every match, since a `record_index` is never a silver `row_id`: every key already in silver counts as a row the load would replace, which is right.
- **The field the user typed.** A failure names a staging column. Which of the walk's columns it is made from is dbt's column lineage of staging (step 4), as `ctl_failures__rows` reads it today: `local_date` from `date_time`, the others their own. Nothing is declared.

- **Done (2026-12-23)**, for every staging model at once: the macro is `select_staging_input(source(...))`, the whole first select. The draft's table is `identifier('webapps_<catalog>.<dataset>.' || :draft)`, the var `draft`: the warehouse fixes the catalog and the schema, the parameter names only the table. Both renamed from the plan's `walk`, a journal entries term (owner, 2026-12-23).

### Step 3: a failure finds its row from what the test returns

- **Nothing is declared about a test.** No list, no `meta`, no guard: each test's own result says whether it named rows.
- **A test that returns the failing rows whole**, `row_id` included, places its failures on those rows: Elementary's `*_with_context` tests, `dbt_utils.accepted_range`, and ours that select the row (`warn_overwritten_rows`, `relationships_where_with_context`).
- **A test that returns no `row_id`**, such as a row count, or a test that returns only a value, fails the draft as a whole, with its message.
- **The convention, the engineer's to follow:** a rule about rows is written as a test that returns them, a `*_with_context` test where there is one. A rule written otherwise still works: its message shows on the draft instead of on the row, which is the hint to change it.
- `meta.description` stays each test's message to the user.
- Checked by compiling only (`dbt compile` in the dev container), never by a load: one test of each kind is read for what it returns.

- **Done (2026-12-23).** A test's columns are its `column_name` and every argument whose value is a staging column (`column_A`, `column_B`, `partition_by`), read from its own arguments in the manifest: no list. A staging column made from no walk column, such as `row_id`, highlights the whole row.

### Step 4: the checks compiled where the web apps read them

- `setup_warehouse`'s dbt task compiles staging and its tests with the var `walk` and staging as `ephemeral`, so that each test's compiled SQL holds staging inline, with no view in between: two walks checked at once share nothing. The project's target written to a volume, `control.webapps_tests` (`--target-path`). Its `manifest.json` holds each test's compiled SQL, its column, its description and its severity. The same compile writes dbt's column lineage of staging there (`--static-analysis strict`, `--generate-info-schema`, as `setup_warehouse` does today): whether the two flags go with an `ephemeral` compile is settled by that compile in the dev container. The volume `staging_lineage` is renamed `webapps_tests`: one volume of the web apps' artifacts.
- An `ephemeral` model takes no contract ([model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts), read 2026-12-23): staging's contract is off for that compile only, never for a load. That a test on an `ephemeral` model inlines it is read in dbt's docs before it is relied on.
- Grants to the web apps' service principal (`grant_webapps.sql`): read on the volume, select on the silver tables the history checks read, and select on `webapps_<catalog>`, which the warehouse reads for them.
- After a change to a staging model or its yml: deploy, then `setup_warehouse`, as today. The web apps read the manifest as they start: `databricks bundle run -t dev webapps` after `setup_warehouse`.

- **Done (2026-12-23), with what the compile found:**
  - dbt v2 inlines an `ephemeral` staging into every test: each test's `compiled_code` in the manifest is runnable as it is, `:draft` its only parameter. The materialization and the contract are switched by the var in `dbt_project.yml`.
  - Two tests read the model's columns from its relation and do not compile on an ephemeral model: Elementary's `expect_column_values_to_be_unique_with_context` (it says so itself) and `dbt_utils.star` in `hypothetical_silver_after_this_load`. `row_id` now takes our `unique_with_context`, and the macro reads staging's columns from its yml in dbt's graph.
  - The static analysis cannot read `identifier(... || :draft)` (`FrontendNotImplemented`) and writes no lineage. So the lineage is a compile of its own, without the var, as before: staging read from bronze, whose columns are the draft's. Both compiles run in the same dbt task, after the build, on the same deployed project.
  - `grant_webapps` grants select on silver's schema, not table by table. It cannot grant on `webapps_<catalog>`: the pipeline's principal has no `MANAGE` there, so the owner grants it (`databricks/README.md`).

### Step 5: Submit checks the draft (GroSens readings)

- The order: the walk's last run read (one not ended is followed, as today), the draft made ready (`prepare_for_submit`), the check, then the load.
- **The check:** one statement on the SQL warehouse (`databricks_api.query`), the walk's table as its parameter. It is assembled from the manifest: every test of `stg_<dataset>`, each wrapped so that whatever it returns becomes one JSON value, `to_json(struct(*))`, beside its description, its column and its severity, then all joined with `union all`. The same shape for every test, whatever it selects.
- **Failures** (severity `error`): the app reads `row_id` in each failing row's JSON. There, the failure shows on that row, which is the `record_index`, in its column when the test names one (through the lineage for a column the user did not type as such), otherwise on the row as a whole. Missing, it shows on the draft as a whole, in the report box. Nothing is sent: the user corrects and submits again.
- **No check, no send (owner, 2026-12-23).** When the check cannot run (Databricks not reached, the quota used up, the checks' artifacts missing, a test that errors), nothing is sent: the user is told the readings could not be checked, the draft is kept, and Submit can be pressed again later. The load runs on the same warehouse, so sending anyway would rarely help, and would hide a broken check.
- **Rows that would be replaced** (`warn_overwritten_rows`'s rows): the overwrite question is asked only then, with how many rows and which days. No such row, no question, and the load runs with `allow_overwrite=false`.
- **Passed:** the load starts and is followed as today, and the walk is locked meanwhile. Its end is read from the run, as today: the walk stays locked until then, so that no edit changes what `ingest` copies. Then the user sees it submitted.
- Whatever the failure display needs from step 1's removals is rewritten here, its lineage read from the volume, not from a view.
- **The one try in `dev`:** deploy, `setup_warehouse`, the app run again; a GroSens walk with one bad value submitted, corrected, submitted again and published.

- **Written (2026-12-23), the one try in `dev` still to come.** Probed from the dev container on dev's GroSens draft with the probe's artifacts: the real statement ran, 23 tests, 8 s with the warehouse awake and 15 s from stopped, and each failure was placed on its row and cell. The check is shared (`submit_flow.py`), so journal entries' Submit checks too: step 6 is its tests' review and its try.

### Step 6: journal entries

Steps 2, 3 and 5 for `stg_journal_entries`: its tests checked for `row_id`, its columns traced to the draft's cells, its pages' Submit. One try in `dev` at the end, as for GroSens readings.

- **Done (2026-12-23), nothing to fix in the tests.** Read in the manifest of a compile with the var `draft`, as `setup_warehouse` compiles it: all 21 tests of `stg_journal_entries` compile with `:draft` their only parameter, and every rule about rows returns them whole, `row_id` included. The row count returns none and fails the draft as a whole, as meant: a walk always has its 40 rows (10 rooms, 4 spots). dbt's lineage traces `absolute_position` to `room`, `bench` and `spot`, `local_date` to `date_time`, the others to their own cells, which are the draft's columns by name.
  - The skipped rule and the business key name their columns only in an expression or in silver's `unique_key`: their failures show on the row, on no cell, as GroSens' do. Kept: a rule written so still works (step 3). One that must point at a cell becomes a column test.
  - The messages of both web apps' datasets no longer say `file`: a user reads them on a draft (`CODING_STANDARDS.md`).
  - **The one try in `dev`:** deployed, `setup_warehouse`, the app run again; a morning walk with one bad value stopped at Submit, no run started, then corrected and submitted: run 993568607448861 `published`, its 40 rows in `slvr_journal_entries`.
- **Open:**
  - The row count's `40` is written in the yml, where GroSens' is read from `ref_rooms`. A load does not say its walk (morning or afternoon), so the rooms cannot be counted for it: a change of `seed_rooms.csv` would fail every journal entries Submit as a whole until the yml follows.
  - The check takes 12 to 18 s: each test reads the draft through Unity Catalog on its own. Step 9.
  - Prod's first deploy of this branch deletes the volume `staging_lineage`, which has `prevent_destroy`: whether that is refused, the docs do not say.
  - The shared web app code says `walk` where it means a draft (`walk_rows.py`, CLAUDE.md's "A draft is a walk"): Walk is journal entries' term (`docs/GLOSSARY.md`), a cleanup of its own. *Done (2026-12-24):* walk is journal entries' word only (`docs/GLOSSARY.md`, Draft and Walk); the shared code, the jobs and the docs say draft: `draft_rows.py`, `draft_row.py` (`DraftRow`, was `WorkInProgressRow`), `webapps.drafts_metadata`.

### Step 7: the docs

As each step lands, CLAUDE.md, `CODING_STANDARDS.md` (Web apps; Drafts and the web apps' database), `ADDING_A_DATASET.md` (a web app's dataset) and `docs/datasets/GROSENS_READINGS.md`, then the journal entries' doc.

- **Done (2026-12-23).** Each step's docs landed with it. For journal entries: `CODING_STANDARDS.md` (a message names no file, staging's first select `select_staging_input`), `ADDING_A_DATASET.md` (the messages, a rule on the model shows on no cell, phase 3's gate as the check works), `GROSENS_READINGS.md`'s messages. CLAUDE.md needed nothing more. Journal entries has no doc of its own (`docs/datasets/JOURNAL_ENTRIES.md`), so none was updated.

### Step 8: the user sees only the check (owner, 2026-12-23)

The user's part ends when the check passes and the load has started: the load loop is the engineer's alone. The web apps no longer follow a load.

- **Goes:** the load dialog's steps, spinner and Done after the start (`load_dialog.py`), `load_step.py`, the polling of the run and the read of the last run as a page opens (`submit_flow.py`), the "did not go through" report, Submit disabled until that read (`on_latest_run_read`), the run read and its end (`load_dataset.get_run`, `is_published`, `databricks_api.get_job_run`, `JobRun`) and the walk page's `is_loading`. The web apps call the Jobs API only to start a run.
- **Stays:** a dialog from the click on Submit to the start: a spinner while the draft is checked, the overwrite question, then "Submitted" and Done, the page's (`submit_dialog.py`).
- **No lock (owner, 2026-12-23, the risk accepted):** the walk can be edited while its load runs. An edit made before `ingest` copies the table goes into bronze unchecked by Submit's check: `audit` judges it all the same, so bad data still never reaches silver, and the load is refused unseen by the user. An edit after the copy waits for the next Submit, a correction. A second Submit while a run is queued starts another run, refused at ingest as loaded before when nothing changed.
- **When a walk starts new:** the day of its last Submit whose load started, in the data's timezone, `<dataset>.<walk>.last_submitted_on` in `webapps.settings`, in place of `last_run_id`. A walk starts new once that day is before today; one never sent goes on. Nothing of it is read from Databricks. No conversion of the old `last_run_id`: dev is reset (`reset_database`), and a walk without the day goes on as never sent.
- **A refused load is noticed by the engineer** in `load_dataset`'s runs: no notification (owner, 2026-12-23).
- **Open:** Submit could pass `ingest` the hash of the rows it checked, so that `ingest` refuses a draft changed since: it already hashes the draft's rows in `record_index` order. Not built: the web app and `ingest` would have to hash the same way.
- **The one try in `dev`:** deployed, `reset_database` (which runs `setup_warehouse`), the app run again; a walk submitted, the dialog ends at "Submitted" once the check passes, and the run published in Databricks.

### Step 9: the draft's rows sent with the check (owner, 2026-12-23)

The check took 12 to 18 s: each of a dataset's tests inlines staging, and each read the draft's table from Lakebase through Unity Catalog on its own, 21 reads for journal entries.

- **Measured in `dev` (2026-12-23), the warehouse awake:** journal entries' check through Unity Catalog 12.6 to 13.9 s; the same tests on the draft's 40 rows given inline 1.5 to 5.8 s, GroSens' 0.9 to 4.2 s. A warehouse that has stopped adds about 6 s.
- **The input:** with the var `draft`, staging reads `inline(from_json(:draft, 'array<struct<…>>'))`, the draft's rows as a JSON array, each value text (`select_staging_input`). Its fields are `record_index`, then bronze's columns but `row_id` and `load_id`, read from bronze's table as `setup_warehouse` compiles the checks, after `create_tables`: no list.
- **The web apps** send the rows they read (`draft_check.make_draft_parameter`): the check judges what the page holds, and the app's service principal reads no table of `webapps_<catalog>`, so it needs no grant there. The one given in `dev` is the owner's to revoke (`databricks/README.md`); prod's is no longer needed before the release. `ingest` still reads the walk's table through Unity Catalog.
- **The lineage stays a compile of its own:** dbt's static analysis cannot read a named parameter, `from_json(:draft, …)` included (`FrontendNotImplemented`, probed 2026-12-23).
- **Open:** the warehouse's start, when it has stopped, about 6 s: the review page could wake it as it opens, a query of its own, some quota per walk.
- **The one try in `dev`:** with step 8's.
