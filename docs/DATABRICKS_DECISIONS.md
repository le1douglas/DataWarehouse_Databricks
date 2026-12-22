# Databricks migration: decisions

One entry per decision. **Decided**: settled by the owner. **Proposed**: recommended, not yet confirmed. A fact that comes from vendor docs names the page and the date it was read.

## D0. The brief (decided, 2026-12-13)
What the owner set out at the start:
- **A complete migration, built up in phases.** First one dataset, without the webapps.
- **Airflow stays the orchestrator**, run locally. *Changed (owner, 2026-12-19):* Lakeflow Jobs take its place, and the webapps talk to Databricks' REST API (D40).
- **dbt v2 runs locally.** The free `dbt` distribution (`pip install dbt`), not the dbt platform. `dbt-oss` is the Apache 2.0 alternative, if the licence ever matters ([upgrading to v2](https://docs.getdbt.com/docs/dbt-versions/core-upgrade/upgrading-to-v2), read 2026-12-13).
- **The webapps come last**, as Databricks Apps on Lakebase. *Changed (owner, 2026-12-15):* they stay local, in the compose next to Airflow, and talk only to Airflow's REST API; Databricks Apps and Lakebase are dropped (Phase 8, D28). *Changed again (owner, 2026-12-20):* with Airflow gone, they move to Databricks Apps, their drafts in Lakebase (D41).
- **Databricks' own docs are the primary source**, because the product changes often.

## D1. The repo (decided, 2026-12-13)
A new GitHub repo holds the full history (`git push --mirror` from a fresh clone) and has no link to the old one: it is not a fork, has no remote to the old repo and is not a branch of it.
- Everything carries over: docs, git standards, hooks, rulesets. What no longer applies is deleted as the migration goes, not up front.

## D2. The first dataset (decided, 2026-12-13)
`plants_batches`, the simpler of the two: it has no gold fact and no `reading_status` rules.

## D3. Environments (decided, 2026-12-13)
There is one Free Edition workspace, so dev and prod are two catalogs in it, named `dev` and `prod` (owner, 2026-12-13). The name needs no dbt macro: the catalog is the profile's `catalog`, from `DBT_CATALOG`, and only schema names go through `generate_schema_name` (D19). The `dw_` prefix was left out knowingly: the metastore is shared by the whole account, so another project in the same workspace would need catalog names of its own.
- Databricks normally gives each environment its own workspace. Free Edition allows only one ([limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations), read 2026-12-13).
- Dev and prod share one SQL warehouse, one daily quota, and possibly one identity that can write both. That is accepted: this is a portfolio project, and prod is not a real production environment.
- dbt keeps its single target. The catalog comes from an environment variable in compose (`DBT_CATALOG`), the way the database does today.

## D4. Workspace objects as code: bundles (decided, 2026-12-13)
A Declarative Automation Bundle (formerly Asset Bundle), `databricks/databricks.yml`, deployed from the dev container with `databricks bundle deploy -t <dev|prod>` from its folder, declares:
- now: the schemas and the landing volumes of an environment's catalog;
- later: the Databricks Apps and the Lakebase project. *Dropped (owner, 2026-12-15):* the webapps stay local (D0), so the bundle declares nothing more for them. *Back (owner, 2026-12-20):* the bundle declares the app and Lakebase (D41).

**Not the catalog** (owner, 2026-12-14): the owner creates `dev` and `prod` in the UI (Catalog Explorer, Create catalog, Use default storage), once each, and grants them as below. The bundle cannot create a catalog here: Free Edition's metastore has no root storage, only default storage, and the API the bundle calls refuses a catalog without a storage location ("Metastore storage root URL does not exist. Default Storage is enabled in your account", `400 INVALID_STATE`, first deploy, 2026-12-14). Its `storage_root` must lie in an external location the caller may use. Only the UI and SQL `CREATE CATALOG` without a location create one on default storage ([default storage](https://docs.databricks.com/aws/en/storage/default-storage), updated 2026-11-10); the API, Terraform and bundles are not mentioned. Weighed and dropped:
- **SQL from a script before the deploy**, the catalog owned by the service principal: it works (`CREATE CATALOG IF NOT EXISTS IDENTIFIER(:catalog)`, the name a bound parameter), but the owner's read access then needs a grant to a group. Unity Catalog refuses one to the system-generated workspace admins group (`UC_SYSTEM_WORKSPACE_GROUP_PERMISSION_UNSUPPORTED`), the workspace's `admins` and `users` are workspace-local, and `account users` grants every user of the account. Owning the catalog gives the owner that access without a grant.
- **`bundle deployment bind`** of a catalog made by hand: not documented for catalogs.
- **`storage_root` in `__databricks_managed_storage_location`**, the workspace's own external location: an internal path, not documented for this.

The UI's grant dialog does not offer the service principal by its display name (only `account users` came up, 2026-12-14). In SQL a service principal is named by its application ID, the `DATABRICKS_CLIENT_ID`, so the owner grants it in the SQL editor: ``GRANT ALL PRIVILEGES ON CATALOG dev TO `<application id>` ``.

**The catalogs' grants** (owner, 2026-12-14): `ALL PRIVILEGES` to `account users` on `dev` and `prod`, and the service principal's own `ALL PRIVILEGES` on top, so the pipeline does not depend on the broad grant, which can be narrowed later without breaking it. Accepted: anyone added to the account later gets full rights on both catalogs, and the owner can write silver and gold by hand (`MODIFY`). Bronze and `ctl_loads` are still guarded by `appendOnly` (D5), and dropping a table needs its owner, the service principal.

Grants: the bundle sets none. The service principal owns what it deploys (the schemas and volumes) and what dbt and setup's DDL create. The owner's access, uploading to `dw_landing` included (D8), comes from the catalogs' grant to `account users`, below; that keeps the owner's email out of the repo. No deployment `mode`: development mode prefixes every resource's name with `[dev <user>]`, and the names are fixed (D3, D19). Prod's schemas and volumes have `prevent_destroy`.
- *Changed (owner, 2026-12-19):* dev's target is in development mode, as the bundle will deploy jobs too (D40). Its prefix is set to `[dev] `: the schemas are `dev_bronze` and so on, the jobs `[dev] <name>`, and the volumes keep their names. The prefix must hold the deployer's name, so only the service principal `dev` deploys dev (D36). The mode would let a job run 4 at a time: `jobs_max_concurrent_runs: 1` keeps it at one. Prod has no mode, and the prefix `[prod] `, which needs no mode (`prod_bronze`, D19).

It does not declare tables: dbt owns the models, and a small SQL DDL run by `setup_warehouse` creates bronze and `ctl_loads`.

From the docs ([bundle resources](https://docs.databricks.com/aws/en/dev-tools/bundles/resources), [direct engine](https://docs.databricks.com/aws/en/dev-tools/bundles/direct), read 2026-12-13):
- Catalogs, schemas, volumes, Apps and Lakebase projects (`postgres_projects`) are all bundle resources.
- Catalogs, schemas and volumes each take a `grants` key (`principal` and `privileges`), and a `lifecycle` with `prevent_destroy`, worth setting on `prod`. The bundles page cuts off before the schema and volume sections, so this was read from the CLI's bundle JSON schema (`bundle/schema/jsonschema.json` in `databricks/cli`, v1.31.0, 2026-12-14).
- Catalogs need the "direct" deployment engine. Since Databricks CLI 1.20.0 it is the only engine: the Terraform one was removed. Set anyway (`engine: direct`).

Free Edition allows the rest (checked in the workspace, as the service principal, 2026-12-14). A schema and a managed volume were created in a catalog made with SQL, and `GRANT` worked on both. The principal holds `CREATE CATALOG` on the metastore through the workspace admins group, but only SQL or the UI can use it here (above).

## D5. Managed tables (decided, 2026-12-13)
Every table is a Unity Catalog managed table. Bronze and `ctl_loads` are append-only: they are created with `delta.appendOnly = true`, so the platform refuses an `UPDATE` or `DELETE`, where today append-only is only a convention. "Append-only tables don't allow deleting existing records or updating existing values" ([table properties](https://docs.databricks.com/aws/en/delta/table-properties), read 2026-12-13).

Catalog commits are not needed: D9's transaction was replaced by D30.

What `appendOnly` refuses, on the Free Edition warehouse (checked 2026-12-14): `UPDATE`, `DELETE`, a `MERGE` with `WHEN MATCHED UPDATE`, `TRUNCATE`, `INSERT OVERWRITE` and `CREATE OR REPLACE TABLE`. It allows `INSERT`, a `MERGE` that only inserts, `DROP TABLE`, and `ALTER TABLE … SET TBLPROPERTIES ('delta.appendOnly' = 'false')`, after which a `DELETE` works.
- **It guards against accidents, not intent** (owner, 2026-12-14): its purpose is that no update or delete reaches bronze or `ctl_loads` by mistake. Whoever may alter or drop the table can still remove data on purpose. Roles and grants that would stop that are a question for later.
- **The DDL of `setup_warehouse` (D20) is `CREATE TABLE IF NOT EXISTS`:** `CREATE OR REPLACE` fails once the table exists.
- **`reset_database` empties by dropping:** the dev catalog's schemas, never the catalog, which only the owner can create again, in the UI (D4). Settled (Phase 6, 2026-12-14): the schemas are the bundle's, and Airflow cannot deploy it, so the reset keeps them and drops every table and view of the catalog's `dw_` schemas, then runs `setup_warehouse`. `DROP TABLE` takes the foreign keys pointing at the table along ([DROP TABLE](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-drop-table), updated 2026-11-04), so the order needs no care beyond views first. `dw_landing` keeps its files (D27).

## D6. Airflow's metadata database (decided, 2026-12-13)
It is Airflow's concern, not the warehouse's. Airflow requires PostgreSQL or MySQL in production, not its default SQLite ([database backend](https://airflow.apache.org/docs/apache-airflow/stable/howto/set-up-database.html), read 2026-12-13).
- **Our own compose, with the `apache/airflow` image**, as today. The Postgres service is taken from Airflow's documented `docker-compose.yaml` ([Airflow in Docker](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html), read 2026-12-13). That file runs Celery with Redis; we keep the LocalExecutor and take only its database.
- **Used by Airflow alone.** Nothing of the warehouse lives in it, Elementary included: Elementary's tables are dbt models in the environment's catalog. The warehouse's Postgres, its `postgres-init` and the port published for Excel go.
- **Not the Astro CLI.** Its convenience (a compose kept for us, Astronomer's runtime image, development commands) does not outweigh a fixed project layout and the undocumented dev and prod stacks side by side, and our compose already does what Airflow's documented one does.

## D7. Observability is deterministic (decided, 2026-12-13)
Observability means a complete record of every test result of every run, queryable afterwards. It comes from Elementary (D13). Databricks' data quality monitoring is not used for it: it is anomaly detection, a learned guess about whether a table is late or short of rows ([data quality monitoring](https://docs.databricks.com/aws/en/data-governance/unity-catalog/data-quality-monitoring/), read 2026-12-13).

## D8. Files land in the landing volume (decided, 2026-12-13)
A person puts a file straight into the landing volume, for example through the Databricks UI, and `file_path` points into the volume. There is no local user files folder and no mount for it. *From Phase 8 (2026-12-16):* a web app's Submit puts its file there too, through Airflow: `load_dataset`'s first task, `move_draft`, copies the draft from the work-in-progress volume, which the webapps and the scheduler share, then deletes it. The webapps never reach Databricks. *Changed (owner, 2026-12-21, D42):* a web app's Submit puts no file there: bronze is filled from its walk's table in Lakebase. The landing volume keeps the files put by hand, such as the plants batches'.

**Where it is** (decided, 2026-12-13): a schema of its own, `dw_landing`, with one volume per dataset, named after it: `/Volumes/<catalog>/dw_landing/<dataset>/<file>`, for example `/Volumes/dev/dw_landing/plants_batches/2026-12-13_batches.csv`. Each dataset is a Unity Catalog object, not a folder. Bronze's schema holds only tables. Grants are per schema, or per volume if a dataset ever needs its own. The bundle (D4) declares the schema and every volume, so adding a dataset adds its volume to the bundle and a deploy (a step for `docs/ADDING_A_DATASET.md`, Phase 5). dbt never writes there.

**The DAG takes a file name, not a path** (decided, 2026-12-13; `file_name` renamed `landing_file_name` and `draft` added in Phase 8, 2026-12-16): `load_dataset`'s params are `dataset` and `file_name`, and `ingest` builds `/Volumes/<catalog>/dw_landing/<dataset>/<file_name>`, the catalog from the environment (D3). The dataset is named once, so the path cannot contradict it: a file in another dataset's volume cannot be loaded under this one. Before the path is used, `ingest` refuses (`refused_at_ingest`, the reason in `state_description`) a `dataset` that is not known, a `file_name` that is not a bare name (empty, holding a `/`, or `.` or `..`, which would reach another volume), and a file that does not exist (`content_hash` null, as a bad path today). *Since Phase 8:* a file that does not exist is found by a Files API lookup before `read_files` (`databricks-sdk`, `get_metadata`, a 404), not by `read_files`' error text. The path reaches SQL as a bound parameter of the connector, never pasted into the SQL text. To check in Phase 2 (S1): that `read_files` takes its path as a parameter.

Replaced by D27 (2026-12-13): ingest's work runs on Databricks, and a file stays where it was put, a refused one too. The earlier proposal, pandas reading the file on the local machine and writing an all-text copy back, is dropped.

Later, once the webapps are on Lakebase (Phase 8), there is no CSV: a submission's rows are copied into bronze from the Lakebase database, registered in Unity Catalog as a read-only catalog, and bronze stays the record. *Replaced (owner, 2026-12-15):* no Lakebase. A submission is a CSV in the landing volume, as any file, so every source goes through the same ingest. *Back (owner, 2026-12-21, D42):* as first written, each walk's rows copied from the registered catalog; `ingest` has a module per source.

## D9. Ingest is one transaction (proposed, replaced by D30 on 2026-12-13)
Kept for the record: D30 gives the same guarantee without a transaction.

The bronze rows and the `landed` row are written in one `BEGIN ATOMIC … END` ([transactions](https://docs.databricks.com/aws/en/transactions/), read 2026-12-13). From the docs:
- Every table a transaction writes must be a managed table with catalog commits, created with `delta.feature.catalogManaged = 'supported'` ([catalog commits](https://docs.databricks.com/aws/en/tables/features/catalog-commits), read 2026-12-13). `CREATE OR REPLACE TABLE` cannot switch it on. The page links a release note, "All Unity Catalog managed tables will be upgraded to catalog commits": whether it is already on by default is not stated.
- DDL (`CREATE`, `ALTER`, `DROP TABLE`) cannot run inside a transaction.
- Transactions run on SQL warehouses, and from the Python SQL connector with `autocommit=False`.
- Databricks' example reads `read_files` inside a transaction with `allow_nontransactional_read => 'true'` (D8).

## D10. Gold's keys (decided, 2026-12-14)
Gold's keys are Unity Catalog's informational PK/FK constraints, declared by dbt v2 model contracts: recorded, not enforced ([constraints](https://docs.databricks.com/aws/en/tables/constraints), updated 2026-11-06, read 2026-12-14).
- **Why informational is enough:** the keys are not there to enforce anything, since the relationships are tested before they reach gold. They exist so that the readers' integrations (Excel, Power BI) and the ERD find them. On Postgres that meant real keys, hence `dbt_constraints`. On Databricks the declared keys are what the downstream tools read: "Publish to Power BI" keeps foreign key relationships in the published dataset (Phase 7).
- **`dbt_constraints` is dropped.** It does not support Databricks: its [README](https://github.com/Snowflake-Labs/dbt_constraints) (read 2026-12-13) lists Snowflake, PostgreSQL, Oracle, Redshift, BigQuery and Vertica only. `restore_keys` goes with it: a `dbt test` declares no constraint, so nothing can add a key back outside a build.
- **Confirmed (2026-12-14).** dbt's [constraints](https://docs.getdbt.com/reference/resource-properties/constraints) page (updated 2026-12-10) now lists `primary_key` and `foreign_key` as definable on Databricks, not enforced; `unique` is not definable. In `dev` (dbt 2.0.19), a contract's `primary_key` and `foreign_key` (`to: ref(...)`, `to_columns`), each with its `name`, are in `information_schema.table_constraints`, the foreign key pointing at the parent's primary key.
- **A recreated table drops the foreign keys pointing at it** (probed 2026-12-14; the Databricks page does not say). dbt counts a foreign key's `to:` as a dependency (it is in the child's `depends_on`), so a `<model>+` build rebuilds the child and declares its key again. A child whose build fails keeps its old rows without that key until its next build: accepted, as nothing in the pipeline relies on the keys.
- **No data tests for the keys.** `dbt_constraints` tested each key before adding it. Now staging's tests and the `ref_` tests guard them, as the coding standards already said of a dim; gold adds none.
- **`row_id` is unique but not declared.** dbt declares no `unique` constraint on Databricks.

D15's ERD is drawn from these constraints, and D16's end of `refresh_gold` depends on them.

## D11. Postgres workarounds dropped (decided, 2026-12-13)
- `unique_key_index`: Databricks has no indexes. Liquid clustering is used only if it is needed.
- The reason behind "`dbt build`, never `dbt run`": Postgres drops dependent views with `CASCADE`, Databricks does not. `build` stays, because it runs the tests.
- `reset_database` no longer closes connections: it drops the tables and views of the dev catalog's `dw_` schemas, keeping the schemas (D5), then runs setup.
- The `publish` pool of one slot stays. It now keeps two `MERGE`s from conflicting and keeps the work under Free Edition's 5 concurrent tasks.

## D12. Databricks features not adopted (decided, 2026-12-13)
Lakeflow pipelines and their built-in data-quality rules, Lakeflow Jobs and Auto Loader. They are built for continuous, automatic ingestion. Here a load is started by hand, one file at a time, can be refused, and runs through dbt and Airflow.
- *Changed (owner, 2026-12-19):* Lakeflow Jobs are adopted (D40). They were turned down with the declarative pipelines, but a job is general orchestration: a run started on request, with parameters, one at a time, its tasks dbt, SQL, notebooks or Python. The declarative pipelines and Auto Loader stay out, for the reason above.

## D13. Elementary stays (decided, 2026-12-13)
Elementary keeps storing test results and failing rows, and its `*_with_context` tests stay. We will not write our own versions of them. Its support for dbt v2 (Fusion) is beta, from package 0.20; the project already uses 0.26.1, the latest (released 11 Oct). Source: [Elementary and dbt Fusion](https://docs.elementary-data.com/oss/integrations/dbt-fusion), [releases](https://github.com/elementary-data/dbt-data-reliability/releases), both read 2026-12-13.
- **The one gap that touches us:** a test that ends in `error` (a compile or SQL error, as opposed to a failure) is not recorded under Fusion. That is a dbt-fusion issue (#686). `ctl_failures__load` reports three kinds of test that judged the load as a whole: row counts, errors (with their error message) and skips. Only the errors are affected. The load is still refused, because the DAG sees `audit` fail, but `state_description` would not say why. Accepted: no fix is written. Only the description is lost, not the refusal; the reason stays in the `audit` task's log.
- **Gaps that do not touch us:** source freshness, exposure and group artifacts, compiled code and the failed-row count missing from the artifact tables, Python tests, JSON schema tests. The failure views read none of them.
- **Not stated anywhere:** Elementary on Databricks *and* dbt v2 together. Each is supported on its own. Nor whether Fusion records skipped tests. The Phase 1 spike settles both.
- **The Phase 1 spike (dbt 2.0.19, Elementary 0.26.1, 2026-12-14):** both work together, and the gap above did not show. A test that errors is recorded, `status` `error`, with the database's message in `test_results_description`; a skipped test is recorded as `skipped`; a failing test's rows are in `test_result_rows` with `row_id`. So a load refused for an error keeps its reason. A dbt or Elementary upgrade repeats the spike's four tests.
- **On the [dbt package hub](https://hub.getdbt.com/elementary-data/elementary/latest/)** (read 2026-12-13), 0.26.1 is marked v2 compatible from its `require-dbt-version` only: its parse check has not been run. The releases page gives 11 Oct, without a year.

## D14. The official dbt VS Code extension (decided, 2026-12-13)
dbt Labs' extension (publisher dbt Labs) replaces dbt Power User in the dev container. It is free, and signing in to a dbt platform account is optional: only a few features need it, such as comparing changes in development ([install the extension](https://docs.getdbt.com/docs/install-dbt-extension), read 2026-12-13).
- It needs a `profiles.yml`, which the project already has.
- It can download and manage its own dbt v2. Instead it uses the dbt v2 of the dev image, set in its `dbt.fusionPath` setting ([configure the extension](https://docs.getdbt.com/docs/configure-dbt-extension), read 2026-12-13), so the extension, `dbt` in the terminal and the DAGs run one version.
- Not confirmed: that it refuses a dbt version outside a supported range. The docs mention only a manifest of known-bad releases (`dbt.badReleasesManifestPath`).
- Its licence is the dbt Product License Agreement ([about the extension](https://docs.getdbt.com/docs/about-dbt-extension), read 2026-12-13).

## D15. The ERD comes from Databricks (decided, 2026-12-13)
dbterd and its VS Code extension go. Gold's entity relationship diagram is the one Catalog Explorer draws from the PK/FK constraints declared in Unity Catalog ([ERD](https://docs.databricks.com/aws/en/catalog-explorer/entity-relationship-diagram), read 2026-12-13), so it depends on D10 declaring them. The ERD page says it shows the primary and foreign key relationships, from any table that has a foreign key constraint; it does not say whether keys that are not enforced appear (Phase 7 checks). `DBT_METADATA_EXPORT_DIR`, the environment variable for `refresh_gold`'s state folder, goes with that folder (D16).

## D16. No OpenMetadata (decided, 2026-12-13)
OpenMetadata is not part of the Databricks project. Its catalog, lineage and ERD are Unity Catalog's (D15).
- The `/dbt-state/metadata-export` folder goes. It held `refresh_gold`'s results for OpenMetadata and the ERD.
- `refresh_gold` loses one of its reasons: it ran before an OpenMetadata ingestion. Its others were a new Excel or Power BI model, and adding back gold's keys. If D10 holds, the keys need no adding back, and `publish` already rebuilds gold (`slvr_<dataset>+`). Expected (2026-12-13): `refresh_gold` is dropped, along with `restore_keys`.
- Done (2026-12-14, Phase 4): `refresh_gold` and `restore_keys` are gone. Each build declares its tables' keys, and `publish` builds gold. Its last reason, bringing `fct_journal_entries__daily` up to today without a load, is `setup_warehouse`'s: its setup build rebuilds every gold table.

## D17. The webapps until Phase 8 (decided, 2026-12-13)
The webapps do not work until Phase 8. Their code stays in the repo, untouched, and their container leaves the compose until then. Loads are tested with files placed by hand in the landing volume (D8). *Ended in Phase 8 (2026-12-16):* the `webapps` service is back in `docker/compose.yaml`, without the user files mount, with the work-in-progress volume, which the scheduler mounts too, and with no Databricks credentials.

## D18. The dev container stays (decided, 2026-12-13)
It remains the one place that holds the images' tool versions, so `dbt`, `pytest` and the rest run by hand at the versions the DAGs use, with Claude Code inside. It is changed for Databricks (Phase 0): no Postgres, no user files mount, the Databricks CLI added, and the extensions of D14 and D15.

## D19. Schema names: dbt's default (decided, 2026-12-13)
No `generate_schema_name` macro. dbt's default names a schema `<target schema>_<custom schema>`, so with the target schema `dw` the schemas are `dev.dw_bronze`, `dev.dw_silver`, `dev.dw_gold`, `dev.dw_control`, `dev.dw_elementary`, `dev.dw_seeds`, the same names as today, in each environment's catalog. The bundle (D4) declares the schemas under these names. One more schema, `dw_landing` (D8), is the bundle's alone: it holds the landing volumes, one per dataset, no dbt model, and follows the same naming.
- *Changed (owner, 2026-12-19):* `dw` is dropped, as each catalog holds only the warehouse: the target schema is the environment's name, so the schemas are `dev.dev_bronze` and `prod.prod_bronze`, `dev.dev_landing` and `prod.prod_landing`. The name repeats the catalog's, accepted: both environments follow one rule and dbt's default still gives it without a macro, where plain names in prod (`prod.gold`) would need one, and dev would no longer test what prod runs.

## D20. What `setup_warehouse` does (decided, 2026-12-13)
It stays, and takes over what `postgres-init` did for the warehouse.
- **The bundle (D4):** the catalogs, the schemas, the volume and the grants. It manages workspace objects; it creates no tables and cannot run the local dbt.
- **`setup_warehouse`:** first the SQL DDL of the tables Python writes and dbt doesn't create (bronze and `ctl_loads`, D5), then the setup build as today (`dbt build --selector setup`). The setup build creates every model, the seeds and Elementary's tables, empty, before the first load.

Why the setup build is still needed, though no reason came from Postgres: a load builds only `stg_<dataset>` (`audit`) and `slvr_<dataset>+` (`publish`), and nothing else ever builds the rest.
- **Elementary's tables:** its on-run-end hook writes to them from the first load's `audit` on.
- **The refs and seeds:** staging's tests read them (`stg_plants_batches` checks `room` against `ref_rooms`, from `seed_rooms`), but they are not upstream of staging.
- **The control views** (`ctl_loads__current`, `ctl_failures__*`): the DAG reads them for `state_description`, and no load builds them.
- **Silver and gold exist before any data**, so datasets load in any order.
- **A changed seed, ref or control view** is rebuilt only by the setup build.

Widening every load's selection instead would rebuild what rarely changes on every load, against the daily quota. The selector's comment that one dbt process creates each schema once no longer applies: the bundle creates the schemas.

## D21. `dbt lint` replaces SQLFluff (decided, 2026-12-13)
SQLFluff is not natively compatible with dbt v2: it works only through the v1 templater ([upgrading to v2](https://docs.getdbt.com/docs/dbt-versions/core-upgrade/upgrading-to-v2), read 2026-12-13). `dbt lint` takes its place, and SQLFluff, its requirements file and its venv go.

## D22. Ids are given by the pipeline, never by the source (decided, 2026-12-13)
**The principle (decided):** `load_id` and `row_id` are given by the pipeline when the data arrives. A source never sends them or generates them: uploading a file, an app's submission or an API response is enough. An id the source has of its own, such as an app's row id in Lakebase, comes in as an ordinary column.

**`load_id` (decided again, 2026-12-22): the run's id, `{{job.run_id}}`.** A load is one run of the job `load_dataset`, and the run already has an id: the Jobs API's `run_id`, an `INT64` "unique across all runs of all jobs" ([Run](https://docs.databricks.com/api/jobs/v2/run), read 2026-12-22), passed to every task as a parameter ([dynamic value references](https://docs.databricks.com/aws/en/jobs/dynamic-value-references)). Stored as `STRING`, its digits. No code makes it, no task hands it on, and the web app knows its load's id from the run it started (`run-now` returns it).
- **What it gives up:** data skipping by `load_id`. The docs say nothing of run ids growing with time, and `dev`'s runs show they do not (2026-12-22: the latest run had a smaller id than one three days older). Once bronze's small files are merged, a file holds random loads and a read by `load_id` scans most of bronze. Accepted by the owner (2026-12-22) for the simpler code: bronze is small, and each load's `INSERT` writes files of its own until a merge.
- **Before:** a uuid v7, made by hand in `ingest` (serverless runs Python 3.12, which has no `uuid.uuid7()`) and handed to the later tasks as a task value, chosen for that data skipping. The loads made before keep their uuid: `load_id` is text, and nothing reads its format but the check of the `load_id` var, which judges only the load being built.
- **A broken reference** (a typo in its braces) is left as its literal text ([dynamic value references](https://docs.databricks.com/aws/en/jobs/dynamic-value-references)): the check of the `load_id` var refuses anything but digits. A known namespace with a wrong name (`{{tasks.nope.result_state}}`, probed in `dev`, 2026-12-22) fails the task instead.
- **A run is never repaired:** a repair (the run's *Repair run*, [repair](https://docs.databricks.com/aws/en/jobs/repair-job-failures)) runs a finished run's failed tasks again inside the same run, under the same run id, so a repaired `ingest` would write a second delivery under the first one's `load_id`. A delivery is sent again as a new run, a new load.

**`row_id` (decided, 2026-12-13): Databricks' `uuid()`, apparently v4**, given in the `INSERT` that fills bronze. It meets every requirement below and gives up only sorting, which nothing needs for correctness; the cost is a full scan for a lookup by `row_id` alone (performance note). Its docs do not state the version; any random UUID meets the requirements. The earlier plan, Python generating one per row at ingest, no longer works for a CSV: under D27 the rows go from the volume to bronze inside Databricks, and never pass through Python. The candidates weighed:
- **Composite**, `load_id` + the row's place in the file: SQL, nothing to generate, sorts by load and then by file order. Not a UUID.
- **v7 built in SQL**, from its bit layout ([RFC 9562](https://www.rfc-editor.org/rfc/rfc9562)): a real UUID. `current_timestamp()` is one value per query, so every row of a load shares the millisecond; file order needs `load_record_number` in the 12 counter bits (at most 4096 rows).
- **A Python job on serverless** that every load goes through: a real v7 in file order, for every route. It adds a job to the bundle, a start-and-wait step in the DAG, and a second kind of compute (see S1). To check: serverless's Python version, for `uuid.uuid7()`.
- **Databricks' `uuid()`** (apparently v4): the simplest, and it meets every requirement below. It gives up only sorting, see the performance note. **Chosen.**

`load_record_number` is no longer the pipeline's: a row's place is the source's to give (D37).

**What `row_id` must satisfy** (from the Postgres codebase, read 2026-12-13):
1. **Unique across every bronze table and every load,** not only within a dataset. `ctl_failures__rows` joins a failing row to a `union all` of every `brnz_` table, and to `brnz_load_metadata_columns`, on `row_id` alone. This rules out an identity column, which numbers each table on its own.
2. **New on every arrival:** a row sent again, and two identical rows in one file, get different ids. `warn_overwritten_rows` finds a replaced silver row by `latest.row_id <> replaced.row_id`, and `unique_columns_in_load_and_silver` tells a duplicate from the row itself by `mine.row_id <> other.row_id`. This rules out a hash of the row's content: a file sent again would keep its ids, and the replaced-rows warning and count would stay silent.
3. **Never changed from bronze to gold:** `cast_select` passes it through, staging's and gold's step CTEs join back on it (at most one row per `row_id` each), silver is staging's rows unchanged, and gold keeps it as a unique key to trace a row back.
4. **The same string after Elementary's JSON:** a failing row is stored as JSON in `test_result_rows` and read back with `->> 'row_id'`, then compared with bronze's value, so the id has one fixed format. The column is named `row_id` in every row a test returns: `ctl_failures` sets `is_single_row` by that key's presence.
5. **Not null, given by the pipeline** (the principle above).

Not required: sorting or time order (no query orders by `row_id` or takes its `min` or `max`; silver's "newest load wins" comes from one load per build), and the UUID format (only the DDL's `UUID` type, the `::uuid` cast in `ctl_failures__rows` and `data_type: uuid` in the yml use it, all `STRING` on Databricks). The review grid in the webapps does not read `row_id`: it places failures by the row's place in the file, 0 for the first row after the header: `load_record_number` on Postgres, `record_index` from Phase 8 (D37).

**Performance of v4 against v7:** Databricks has no indexes, so joins on `row_id` (hash joins), silver's replace (on the business key), gold's readers and appends cost the same with either. The difference is a lookup by `row_id` alone, as `ctl_failures__rows` does: under v7 a load's ids share a time prefix, each file covers a narrow range and data skipping reads about one file; under v4 every file's range spans nearly all ids and the lookup scans the whole table, slower as bronze grows. Two ways to soften v4: add `load_id` to the lookup, which skips by load whatever `row_id` is (and helps v7 too), or liquid clustering on `row_id`, which rewrites files against the quota. String statistics are truncated ([data skipping](https://docs.databricks.com/aws/en/delta/data-skipping)); v7's time prefix comes first and survives it. On Postgres the cost of v4 was larger, random inserts into the primary key's B-tree, which is why bronze used v7 there.

**Type:** Databricks has no UUID type, so both are `STRING`. Lakebase is Postgres 18 (owner, 2026-12-13), which has `uuidv7()`, but by the principle the app's table does not make `row_id`.

## D23. dbt's state folders: one per role (decided, 2026-12-13)
What dbt writes stays in `/dbt-state/<RELEASE>/`, one folder per role, each with its own target and logs, so no dbt command overwrites a manifest or a partial parse that another one reads: `setup-build` (`setup_warehouse`), `load` (the load DAG's builds) and `interactive` (any command that names no target). `metadata-export` goes (D16).
- **The dbt extension (D14)** uses `interactive`, like a `dbt` command typed in the terminal, as dbt Power User does today.
- **dbt v2's names** are `DBT_ENGINE_TARGET_PATH` and `DBT_ENGINE_LOG_PATH`, and the flags stay `--target-path` and `--log-path` ([logs](https://docs.getdbt.com/reference/global-configs/logs), updated 2026-12-10). The compose sets the new names. v1's names still work (tried, 2026-12-14), undocumented.
- **Not confirmed:** that the extension reads them from the dev container's environment. Before they were set it wrote `target/` and `logs/` into `data_build_tool/`.

## D24. dbt v2 comes in through a requirements file (decided, 2026-12-13)
dbt v2 is a package in `docker/pipeline/requirements-dbt.in`, locked with `uv pip compile` like every other venv, not a binary added in the Dockerfile.

## D25. Power BI Desktop (decided, 2026-12-13)
Power BI is used through Power BI Desktop. Nothing is published to the Power BI service, so its Premium or Fabric capacity is not needed. "Publish to Power BI", which D10 names as the reader that keeps foreign key relationships, is therefore not used: whether Desktop imports relationships from Unity Catalog's keys is still open (Phase 7). D10's other reason, the ERD (D15), is unaffected.

## D26. The Databricks credential is in `.env` (decided, 2026-12-13)
The credential is a service principal's OAuth secret (D36).

The token that Airflow, dbt and the Databricks CLI use to reach Databricks is kept in `.env`. A Databricks secret cannot hold it: a local process must already be signed in to read one. Secret scopes are for credentials that something running inside Databricks needs, such as an app in Phase 8 ([secrets](https://docs.databricks.com/aws/en/security/secrets/), read 2026-12-13).

## D27. The load does not depend on how data reaches bronze (decided, 2026-12-13)
Whatever the source (an app submission, a CSV uploaded by the engineer, an API later), a load is the same: a `load_id`, its states in `ctl_loads`, `audit`, `publish`, and refused if it fails its tests. Only the step that fills bronze depends on the source.
- **`refused_at_ingest` stays**, with its reason in `state_description`, for every source: an engineer's upload can be wrong too, and an API's schema can drift. A CSV keeps the header check and the loaded-before check.
- **Until Phase 8**, the CSV uploaded by the engineer through the Databricks UI is the only source, a temporary version built in Phase 2.
- **From the app (Phase 8):** a "done" button ends a submission and starts its load, from ingest to publish, with no one starting it by hand (owner, 2026-12-13). How the app, on Databricks, reaches the local Airflow is D28. *Built (2026-12-16):* Submit starts `load_dataset` through Airflow's REST API; the app is local (D0).
- **Ingest's work runs on Databricks** (decided, 2026-12-13): SQL on the warehouse, or a serverless job that Airflow starts and waits for, so a file never travels to the local machine. Airflow still orchestrates the whole load, one DAG run from ingest to publish. Which of the two is Phase 2's.
- **A file stays where it was put** (decided, 2026-12-13), loaded or refused. It does not move. *Settled in Phase 8 (owner, 2026-12-15):* this is about the pipeline, which never moves or deletes a file of the landing volume. A draft submitted again the same day overwrites its file there, the source's doing; bronze and `ctl_loads.content_hash` keep every load. *Changed (2026-12-21, D42):* a web app writes no file; its walk's table holds the latest version, bronze every one.
- **The loaded-before check is a hash of what arrived, for every source** (decided, 2026-12-13): `ctl_loads.content_hash`, checked by `ingest` as today, so the source provides nothing for it. A CSV is its file's bytes. An app submission (Phase 8) is a hash of its rows, computed by ingest's SQL from the Lakebase catalog before the copy into bronze: each row with `brnz_<dataset>`'s columns in a fixed order, the rows in their submission order, then `sha2`. The order must be explicit (an ordered aggregation), or the same submission could hash differently. *Replaced (2026-12-15):* no Lakebase; an app submission is a CSV, hashed as any file, its draft's bytes moved unchanged. *Back (owner, 2026-12-21, D42):* a submission's hash is its walk's rows', bronze's columns in order, the rows in `record_index` order. A hash names one delivery's content, not the same data from two sources, which silver's key finds (D32). Identical content goes through when the load has `allow_overwrite`.
- **No fallback is built in advance** (2026-12-13): if `read_files` does not work, the owner decides then what replaces it. There is no transaction around it (D30).

## D28. How the app starts a load (deferred to Phase 8, 2026-12-13; decided, 2026-12-15)
*Changed (owner, 2026-12-19):* the webapps start a load through Databricks' Jobs API, not Airflow's, and follow it by polling the run; they upload the draft and look files up through the Files API themselves (D40). It stays so once they run as a Databricks App (D41). *Changed (2026-12-21, D42):* they upload no draft and look up no file; a page finds its walk's run through the Jobs API (`find_latest_job_run`).

*Decided (owner, 2026-12-15):* the question goes away with D0's change. The app is local, next to Airflow, and starts `load_dataset` through Airflow's REST API, as the webapps did before the migration: no request file, no polling. It asks the landing volume through two more DAGs, `find_landing_file` and `restore_draft`, and waits for their XCom, a yes or no. The idea below is not built.

The owner is not convinced by the idea below; it is decided in Phase 8, with the webapps. Only the requirement is settled (D27). The app cannot call the local Airflow. An idea, not proposed: "done" writes a request file for the submission into a volume, and Airflow checks that folder every minute through the Files API and starts `load_dataset` for each request.
- **Why:** listing a folder is a REST call and should need no SQL warehouse, so waiting costs no quota. Polling the warehouse or Lakebase would keep it awake or wake it from scale-to-zero.
- **Accepted consequence:** loads run only while the local Airflow is up. Requests made while it is down wait in the folder.
- **To check:** that an app can write to a volume (volumes are a resource type an app can be given), and that the Files API lists a folder without starting compute.

## D29. Excel stays a reader (decided, 2026-12-13)
Excel may read gold, next to Power BI Desktop (D25). Phase 7 keeps both.

## D30. Ingest writes bronze first, then `landed` (decided, 2026-12-13)
No transaction: ingest writes the file's rows into bronze in one `INSERT` (one Delta commit), and only after it succeeds, the load's `landed` row in `ctl_loads`. It replaces D9.
- **The guarantee is the same:** a `landed` row never exists without its rows.
- **If ingest stops between the two writes,** bronze holds rows whose `load_id` has no row in `ctl_loads`. Nothing reads them: staging selects only the load the DAG names, and the failure views join through `ctl_loads__current`. They stay in bronze as a record of what arrived, as bronze's rows always do. The loaded-before check finds no load for the file, so it can be sent again, under a new `load_id`.
- **What goes with the transaction:** catalog commits on bronze and `ctl_loads` (D5), `allow_nontransactional_read` on `read_files`, and Phase 8's question whether `BEGIN ATOMIC` can read from a Lakebase catalog (moot: no Lakebase, 2026-12-15).
- **Unchanged:** a load that stops after `landed` stays open and blocks only the same file, until a person ends it.

## D31. Time zones: the system in UTC, the data in Amsterdam (decided, 2026-12-13)
- **System default, UTC:** the SQL warehouse's and dbt's session time zone.
- **Data default, `Europe/Amsterdam`:** every datetime carries its zone, or staging adds the `timezone` var (`Europe/Amsterdam`) to it explicitly, as `cast_select` does today, with a warning every time the assumption is made. Parsing then never depends on a session setting. *Built otherwise (Phase 2):* staging adds no zone. `cast_select` accepts only a datetime that carries an unambiguous one, so a time without a zone is null and its row is refused, never assumed Amsterdam's. The `timezone` var is used only for gold's today (`fct_journal_entries__daily`).
- **Consequence:** a `TIMESTAMP` is an instant, and taking its day (`to_date`, `date_trunc`) gives the UTC day. Every day in silver and gold is `local_date`, the day as the source wrote it, never a timestamp's day, so the rules already avoid this. Phase 5 checks gold's models for it, the date spine of `fct_journal_entries__daily` included.

## D32. Silver is written with `merge` (decided, 2026-12-13)
Silver's incremental strategy is `merge` on `unique_key`, Databricks' default, in place of Postgres' `delete+insert`. The result is the same: audit's tests guarantee the keys are unique within a load, so each key of the load matches at most one row of silver. The replaced-row warning does not depend on it: `warn_overwritten_rows` is a test on staging, run by `audit`, and the count of replaced rows still reaches the published row's `state_description`. *Changed (owner, 2026-12-21, D42):* its severity comes from the load's `allow_overwrite`: a warning when true, as before, an error when false, which refuses the load. Every web app's Submit asks; a file put by hand is loaded again with the parameter.

## D33. Bronze's metadata columns: no parent table (decided, 2026-12-13)
Databricks has no table inheritance, so `brnz_load_metadata_columns` goes, with no view in its place.
- **Each bronze table declares `row_id`, `load_id` and `load_record_number` itself**, in its DDL. The list must agree with `LOAD_METADATA_COLUMNS` (`database.py`) and the `load_metadata_columns` var, as today.
- **The parent had one reader,** `ctl_failures__rows`, for a failing row's `load_record_number`. The model already unions every `brnz_` table, found by pattern (`collect_source_rows`), so that union also returns `load_record_number`, and the `brnz_load_metadata_columns` source goes. A new dataset is still picked up with nothing to add.
- `docs/CODING_STANDARDS.md` and `docs/ADDING_A_DATASET.md` lose `INHERITS` when bronze's DDL is ported (Phase 2).

## D34. Airflow reaches Databricks through the Databricks provider (decided, 2026-12-13)
`apache-airflow-providers-databricks`, Airflow's official package for Databricks, in place of psycopg: its `DatabricksSqlHook` in Python tasks (`ingest`, the `ctl_loads` writes, the failure reports), its `DatabricksSqlOperator` for a task that is SQL alone. The dbt tasks stay `BashOperator`s, by design: Airflow's dbt provider (`apache-airflow-providers-dbt-cloud`) only triggers jobs on the dbt platform, and Astronomer's Cosmos, the known option for local dbt, makes one task per model, where `audit` and `publish` are one `dbt build` each. The credential stays in `.env` (D26): Airflow reads the connection from an environment variable (`AIRFLOW_CONN_DATABRICKS_DEFAULT`) built from it. The provider's job operators (`DatabricksRunNowOperator`, `DatabricksSubmitRunOperator`) are there if a job is ever chosen (S1). The provider goes in `requirements-airflow.in` (D24's way).

## D35. No Dependabot (decided, 2026-12-14)
`.github/dependabot.yml` is deleted, and the new repo has no Dependabot branches. Its security alerts and automatic security fixes are off in the repo settings. The base and uv images in `docker/Dockerfile` keep their pinned digests, which now change only by hand.

## D36. Sign-in: OAuth M2M with a service principal (decided, 2026-12-14)
*Changed (owner, 2026-12-20):* this is the pipeline's sign-in, and the local web apps' in dev. Deployed, the web apps sign in as their app's own service principal, whose secret Databricks keeps (D41).

Airflow, dbt and the Databricks CLI sign in as one service principal, with an OAuth secret, for dev and prod alike (D3). The owner chose it over a personal access token, which Databricks calls legacy.
- *Changed (owner, 2026-12-19):* one service principal per environment. Dev's is named `dev`; the one dev and prod shared is deleted, and prod gets its own in Phase 9. `dev` also has `MANAGE` on the `dev` catalog, granted when it took over objects it did not own.
- **Free Edition allows it:** a workspace admin adds the service principal and generates its secret in the workspace (Settings > Identity and access > Service principals), with no account console. Done by the owner, 2026-12-14. The docs say so ([manage service principals](https://docs.databricks.com/aws/en/admin/users-groups/manage-service-principals), updated 2026-11-05; [OAuth M2M](https://docs.databricks.com/aws/en/dev-tools/auth/oauth-m2m), updated 2026-12-02), but say nothing of Free Edition.
- **The secret has all APIs, for now.** Scopes cannot be changed after a secret is generated, and which ones the bundle needs is not documented. What the service principal may do is limited by its grants, set by the bundle (D4). Once the tools' needs are known, a scoped secret replaces it (five per service principal are allowed). The `authentication` scope is never given: a secret holding it can mint tokens of any scope ([scope modifiers](https://docs.databricks.com/aws/en/dev-tools/auth/scope-modifiers), updated 2026-11-19).
- **It is a workspace admin:** it holds `CREATE CATALOG` on the metastore through the workspace admins group (seen 2026-12-14). Narrowing that belongs with the scoped secret and the roles question, later. *Changed (owner, 2026-12-20):* `dev` is no longer an admin, and `prod` never was: nothing they do needs it (roadmap, Phase 9, step 4).
- **Lifetime:** at most 730 days, and deleted after 90 days unused, so a project left idle that long needs a new secret.
- **In `.env` and `.env.prod` (D26):** `DATABRICKS_HOST`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` (the names the CLI and SDK read, [env vars](https://docs.databricks.com/aws/en/dev-tools/auth/env-vars)), and `DATABRICKS_SQL_WAREHOUSE_HTTP_PATH`. `docker/setup/01_setup_env.ps1` does not write them yet (Phase 0, question 4).
- **dbt v2: confirmed with `dbt debug --connection` (dbt 2.0.19, 2026-12-14).** Its [Databricks setup](https://docs.getdbt.com/docs/core/connect-data-platform/databricks-setup) page (updated 2026-12-09) documents `auth_type: oauth` only as a browser sign-in, and no `client_secret` key. dbt v2 takes dbt v1's keys anyway: `auth_type: oauth` with `client_id` and `client_secret`, from `DATABRICKS_CLIENT_ID` and `DATABRICKS_CLIENT_SECRET`, fetches a token and connects. `auth_type: databricks_cli` fails before connecting (`missing field 'token'`). Because the keys are undocumented, a dbt upgrade runs `dbt debug --connection` again before anything else. The profile also strips the trailing `/` from `DATABRICKS_HOST`.

## D37. A row's place is the source's to give (decided, 2026-12-14)
The row number is a property of the source, and only the source can provide it (owner, 2026-12-14). `load_record_number` stops being a load metadata column: bronze's metadata is `row_id` and `load_id`, both given by the pipeline (D22).
- **Why it existed:** to trace a failure back to the row it came from. The webapps place each failure on their grid by it (`python/src/_shared/ui/work_in_progress_grid.py`), and `ctl_failures__rows` and the failures report carry it for that.
- **Why the pipeline cannot give it on Databricks:** `read_files` gives no row position for a CSV and documents no row order (Phase 2, question 1). Under D27 the file never passes through Python.
- **Each source:**
  - a webapp knows its rows and sends the row number as a column of the dataset's own, as D22 allows for "an id the source has of its own". `plants_batches` included, once it has a webapp;
  - an API read by Airflow: the response's order is the source's, and the ingest code records it as it reads;
  - a file placed by hand: either it carries a row number as a column, or its order is irrelevant. A row number is useful to user-facing applications, and uploading a file to Databricks is not one, so a failure that is descriptive but cryptic is enough there: its `row_id`, the field and the text the file sent (owner, 2026-12-14).
- **The column** is `record_index` (owner, 2026-12-14): the row's place in what the source sent, 0 for the first row after the header, so it is the index of the source's own rows (a webapp's draft, its grid's row id). It is about the file, the intake, not the data: it stays in bronze, and staging, silver and gold leave it out. A new name, so it is not mistaken for the pipeline's old `load_record_number`. `ctl_failures__rows`, the failures report and the webapps' failure placement read it from bronze (Phase 8). `ctl_failures__rows` reads it as a column of its own and leaves it out of the text the file sent, with `row_id` and `load_id` (owner, 2026-12-14).
- **Consequence:** ingest can be SQL on the warehouse alone, as S1 proposed and D27 decided.

## D38. Staging's decimals are `decimal(10,2)` (decided, 2026-12-14)
Every decimal column of staging is `decimal(10,2)` (owner, 2026-12-14), revisited if a dataset ever needs more precision.
- **Why:** Databricks has no decimal without a fixed scale. A bare `numeric` or `decimal` is `decimal(10,0)` ([DECIMAL](https://docs.databricks.com/aws/en/sql/language-manual/data-types/decimal-type), updated 2026-09-11), so `1.5` became `2` (probed in `dev`, 2026-12-14). `double` needs no scale but is inexact (`1.005` rounds to `1.00` in gold). `decimal(10,3)` was proposed; 2 decimals is what gold shows anyway.
- **Replaces** `CLAUDE.md`'s "silver keeps the precision the source sends": silver keeps 2 decimals, on purpose (owner, 2026-12-14). `1` is stored `1.00`; `1.234` is `1.23`. The text as sent stays in bronze.
- **Consequences:** `try_cast` rounds a value with more decimals half away from zero, without a word, before the data tests see it: a range's end is judged after rounding (`10.004` passes "between 0 and 10" as `10.00`, which Postgres refused). 8 digits before the point leave room for a typo (`1000000`) to reach the range tests and be refused with their message, instead of becoming null.

## D39. Excel reads gold through the Databricks ODBC driver (decided, 2026-12-14)
The Excel daily sheet keeps reading over ODBC: a User DSN with the Databricks ODBC Driver (2.8.2 or later), OAuth in the browser with the owner's own account (`AuthMech=11`, `Auth_Flow=2`), default `Catalog` and `Schema` set to the environment's gold ([ODBC authentication](https://docs.databricks.com/aws/en/integrations/odbc/authentication), updated 2026-10-09; [compute settings](https://docs.databricks.com/aws/en/integrations/odbc/compute), 2026-09-11).
- **Why:** the workbook already reads an ODBC data source, so only its DSN and its query's table change. The other documented way, the Databricks Excel Add-in ([Excel](https://docs.databricks.com/aws/en/integrations/excel), 2026-10-29), signs in by SSO and fills sheets through its own functions, so the workbook would be rebuilt around it, and on Windows it installs from a shared folder as a trusted add-in catalog.
- **Decided (owner, 2026-12-14),** after the trial (roadmap, Phase 7): the DSN signs in and the sheet's types read right. Excel on the web, the Add-in's other reason (with its scheduled refresh, in Public Preview), is not used. The ODBC driver is current, not legacy: renamed from the Simba Spark ODBC Driver in February 2026, its download page updated 2026-12-11; only its personal access token sign-in is called legacy.
- **Consequence:** refresh happens in Excel on the desktop only, while the file is open (on open, or every N minutes).
- **A query is SQL, not navigation:** `Odbc.Query("dsn=<dsn>", "select * from <catalog>.dw_gold.<table>")`. Power Query's navigation (`Odbc.DataSource`) sends about 20 metadata calls a refresh, one after another, about 20 s; the SQL skips them, about 3 s (tried by the owner, 2026-12-14).

## D40. Lakeflow Jobs orchestrate the pipeline, in place of Airflow (decided, 2026-12-19)
Every DAG becomes a Lakeflow Job in the bundle, and the local webapps talk to Databricks' REST API, as they talk to Airflow's today. Airflow, its Postgres, the DAGs and the Databricks provider (D34) go. Amends D0, D12 and D28. Planned and probed in the roadmap's Phase 8.1, where each probe's result is recorded.
- **Why it can work:** nothing needs Databricks to call the local machine. Every reader pulls: Excel and Power BI query gold when refreshed, the `ctl_` views are read on demand, no DAG is scheduled, and a webapp only waits for the answer to its own request. A local client calling Databricks is ordinary REST.
- **dbt v2 in the native dbt task** (probe 1): Databricks' dbt task, its library `dbt` at our lock's version in place of the documented `dbt-databricks<2.0.0`. The task is documented; only the library is not, as users report and Databricks' blog says v2 support "is on the way" ([How to get the most out of running dbt on Databricks](https://www.databricks.com/blog/how-get-most-out-running-dbt-databricks), 2026-10-19). Probed in `dev`: `dbt deps` and a build of a seed, a view and 13 tests passed. Each task pays about 30 s to start, whichever dbt (v1 was no faster): accepted. Risks accepted: the package and dbt's driver come from dbt's hosts, which Free Edition's unlisted network allowlist reaches today; the binary must run on `aarch64` and `x86_64`.
- **The webapps poll** (probe 3): Submit uploads the draft to the landing volume (Files API) and starts the load job (`jobs/run-now`) (*changed, 2026-12-21, D42:* it uploads nothing, `ingest` reads Lakebase); the load dialog polls the run (`jobs/runs/get`) every 1 s, each task a step; a stopped warehouse stayed stopped through it. Notification (Lakebase's LISTEN/NOTIFY) was weighed and not taken: a notification is lost when nobody listens and a run that dies sends none, so polling is needed anyway.
- **Databricks builds the report** (probe 2): the job's last task, a notebook task, the only type that hands a value back, builds its load's report from `ctl_loads__current` and the `ctl_failures` views, and the webapp reads it once (`jobs/runs/get-output`), up to 5 MiB, flagged when cut; `ctl_failures__rows` keeps every failure. The webapp never sees a `load_id` and never queries the views. *Replaced (owner, 2026-12-22, Phase 10.4.4):* the web apps query the views, `ctl_loads__current`, `ctl_failures__load` and `ctl_failures__rows`, by the load's `load_id`, the run's id, which they hold (D22); the notebook task, the report's json, shaped twice, and its 5 MiB cap go. The views are the contract: dbt models with a yml, built and tested in every environment. The staging lineage a failing field is traced with is dbt's own, written by `setup_warehouse` into a volume of `control` and read by `ctl_failures__rows` (Phase 10.4.5); the app's principal reads that volume itself, as a view's owner's rights do not reach a volume (probed in `dev`).
- **One run at a time per job, guards, and the rule** (probe 4): Lakeflow Jobs have nothing to keep different jobs apart. Each job runs one at a time, Databricks' default; setup and reset start with a guard that refuses while a load is queued or running; the rule stays for the rest: no setup, reset or `bundle deploy` while a load runs (*a `bundle deploy` may, since 2026-12-20:* `sync_mode: immutable`). No shared pool, no merged job.
- **Each step its task type:** dbt tasks for `audit` and `publish`, SQL tasks for the state writes, a notebook task for the report, a Python script task for `ingest`. *Changed (2026-12-22):* one SQL task, `record_outcome`, for the states after `landed` (Phase 10.4.2), and no report task (above).
- **The bundle deploys the code:** `bundle deploy -t dev` from the working copy, prod from the release tag. dbt is developed as now, against `dev` from the dev container; the Python is tested with pytest and run from the dev container against `dev`, its work in plain functions behind thin task entry points; a deploy only for a load end to end.
- **The webapps' identity** (probe 5): one service principal per environment, from Phase 9; until then the existing one, through the webapps' own variables. *Changed (owner, 2026-12-20):* each environment's is its app's own (D41). A job runs as its run-as identity, not as the one that started it.

## D41. The web apps are a Databricks App, their drafts in Lakebase (decided, 2026-12-20)
The NiceGUI server of the web apps runs as a Databricks App, one per environment, deployed by the bundle. Amends D0, D4, D36 and D40. What was measured, the docs read and the steps are in the roadmap's Phase 8.2.
- **Why now:** they were local to reach the local Airflow (D28), which is gone (D40). Since then they only call Databricks' REST APIs, which an app does as well.
- **What it gives:** the growers open them on any device, over https, which the pen's Web Bluetooth needs (today it works on `localhost` only); no prod PC, image or env file; and no service principal and yearly secret to keep for the web apps, as each app has an identity of its own.
- **The drafts go to Lakebase,** as an app's local disk is lost at each restart and deploy. Measured in `dev`, from an app: about 3 to 5 ms a save, against 173 to 195 ms to a volume, too slow at every edit.
- **A draft is its whole csv,** the text in one row, keyed by its dataset and name: the smallest change to the code, and as fast as one row per position. A save reads it, replaces its one position and writes it back only if the draft is still what was read, otherwise again, so people in different positions do not undo each other. One row per position is Phase 10.1's. *Replaced (owner, 2026-12-21, D42):* one table per walk, one row per position.
- **A Lakebase project per environment** (owner, 2026-12-20), `webapps-dev` and `webapps-prod`, each made and managed by its environment's service principal, with one branch, `main`, so `dev` has no right on prod's drafts. Free Edition's limits say one project per account ([limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations), updated 2026-11-16), but a second one is not refused: if Databricks enforces it one day, the two go back to one project with a branch each. *Replaces* one project, a branch per environment. *Weighed again and kept (owner, 2026-12-22):* one project with a branch per environment, for Free Edition's limit, was dropped, as D42 reads each environment's walks through a Unity Catalog catalog of its own, and "You can't register a branched database as a separate Unity Catalog catalog": a branch made from a registered database inherits its registration, and a second registration fails ([register in Unity Catalog](https://docs.databricks.com/aws/en/oltp/projects/register-uc), updated 2026-10-07). The way back, if the limit is enforced, is not a branch but one branch with a Postgres database per environment, each registered ("To expose multiple databases, register each one separately", same page), not probed. Both projects' computes were found disabled after about a day without a connection (2026-12-21), and enabled again by the owner (`databricks/README.md`, The web apps' catalog).
- **Dev keeps the local container** (`webapps` in the compose), to write code with a reload at each save, on the same drafts as dev's app: a draft in dev is anyone's to change or delete. Prod has the app only.
- **Submit, the job and the pipeline do not change:** the csv still goes to the landing volume. *Replaced (owner, 2026-12-21, D42):* Submit writes no csv; `ingest` reads the walk's table.
- **Accepted:** every grower signs in to Databricks, as an app cannot be public. On Free Edition an app stops 24 hours after its start: the owner starts and stops it by hand. With Databricks down or the quota spent, the pages are gone too, and no fallback is planned.
- **Weighed and dropped:** staying local (the reason for it is gone); the drafts in a volume (the latency); a job that starts and stops the app (not needed while this is for testing).

## D42. A web app's submission goes to bronze from Lakebase, one table per walk (decided, 2026-12-21)
A walk's rows are copied into bronze from Lakebase, through the web apps' database registered in Unity Catalog, with no csv in the landing volume, and a draft is one row per position in a table of its own per walk. Amends D8, D27, D28, D32, D40 and D41. The design, the docs read and the steps are in the roadmap's Phase 10.1.
- **Why:** the csv had become a step in between: the rows are in Postgres already, and Unity Catalog reads them where they are. A table per walk gives a save that writes only its row, and drafts that can be queried.
- **Through Unity Catalog:** registering a Lakebase database "creates a read-only Unity Catalog catalog", read by serverless compute, its queries run "on your Lakebase compute" ([register in Unity Catalog](https://docs.databricks.com/aws/en/oltp/projects/register-uc), read 2026-12-21). One catalog per environment, `webapps_dev` and `webapps_prod`, registered by the owner, as registering creates a catalog (D4; probed in `dev`, 2026-12-21, Phase 10.1 step 2: Free Edition allows it, on serverless).
- **The tables:** one Postgres schema per web app, one table per walk, named after it (`journal_entries.morning`, `grosens_readings.grosens`), a web app's very different inputs each in its own. Its columns: `day`, the day the draft was started, the draft's own and never sent; `record_index`, its primary key (D37); then bronze's columns in bronze's order. Every column is text, as in bronze: a type would only help the app's checks, and the warehouse would not rely on it. No `saved_at`: a save writes only its row. `webapps.drafts` goes, `webapps.settings` stays.
- **The latest version in Postgres, every version in bronze:** nothing deletes or restores a walk's rows. They stay after Submit and are what bronze got, as the walk is read-only while its run has not ended. The next day replaces a sent draft; one never sent goes on. If Postgres loses its rows, the walk starts new: what was sent is in bronze and silver.
- **A draft's state is read, not stored:** from its rows, its walk's runs (the Jobs API's `job_parameters`, matched by the app, as the API filters on none) and `ctl_loads`. No table of drafts.
- **The overwrite question at every Submit:** "if data for this day was already submitted, overwrite it?", the load's `allow_overwrite`, a var of `audit`, deciding `warn_overwritten_rows`' severity (D32). The logic stays once, on silver's real key, for every source. Accepted (owner): a no that meets earlier rows is a refused load, its rows in bronze and `ctl_loads` as a record.
- **`ingest`, a shared part and a module per source:** the shared part checks the columns against bronze's, gives `row_id` and `load_id` (D22), copies in one `INSERT … SELECT`, writes `landed` or `refused_at_ingest` (D30) and refuses content loaded before (D27); a source gives its rows as text, its `uri` and `content_hash`. `ingest_file` reads the landing volume; `ingest_lakebase` a walk's table, its `uri` the table's Unity Catalog name, such as `webapps_dev.journal_entries.morning`. A later API writes its response to the landing volume as a json file, read by `ingest_file`.
- **Weighed and dropped:** keeping the csv (a step in between); `ingest` connecting to Postgres itself (a second sign-in, more code); Lakebase's Change Data Feed, which refuses a catalog on default storage, the only kind Free Edition has ([Lakebase Change Data Feed](https://docs.databricks.com/aws/en/oltp/projects/lakehouse-sync), read 2026-12-21); one table per dataset (a walk is the app's unit; a new walk needs a table); a table of drafts, a uuid or a day in the key (nothing is kept but the latest version); asking silver from the app before Submit (silver's key is staging's, and the logic would be written twice); emptying Postgres after the load and restoring from bronze (only a correction of another day would need it, not planned).

## Possible simplifications
Not decided. Each one is checked against the docs and settled in the phase named.

### S1. Ingest as SQL on the warehouse, not a serverless job (Phase 2)
D27 leaves the choice open. SQL on the warehouse goes through the connector Airflow already uses. A serverless job would add a job resource to the bundle, code deployed to the workspace, and a start-and-wait loop in the DAG. All of ingest's work may be SQL:
- **sha256:** `read_files` with `format => 'binaryFile'`, and `sha2(content, 256)`.
- **Header check:** the file's first line, compared with `brnz_<dataset>`'s columns.
- **Into bronze:** `INSERT … SELECT FROM read_files(...)`, every column as text.

Checked (Phase 2, question 1): `read_files` gives no row position, so the owner decided that a row's place is the source's to give (D37), and nothing is left for a job.

### S2. One Airflow stack for dev and prod (after the migration)
For now the two stacks stay (owner, 2026-12-13): prod keeps running only code from a git tag as a separate build. This is reconsidered once the migration is finished.

Today dev and prod are separate local stacks. With the environments as catalogs (D3), one Airflow could take the catalog as a parameter, which halves the compose, the images and the setup scripts. The cost is that "prod runs only code from a git tag" stops being a separate build and becomes a convention. Only worth it if that guarantee can be kept another way: a safeguard is not dropped because only the engineer runs prod.

## Open
D28 is deferred to Phase 8.
