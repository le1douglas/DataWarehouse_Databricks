# Databricks migration: roadmap

The warehouse moves from Postgres to Databricks Free Edition, in a repo of its own. dbt moves from Core 1.x to v2 (the Fusion engine), still run locally and orchestrated by a local Airflow (D0). The rules stay as they are: bad data never reaches silver, bronze is append-only, and gold is where the modeling happens.

The plan builds up in phases. Each phase ends with something that runs end to end, and each one opens with questions that are answered from the vendor's docs before any code is written. Databricks and dbt v2 both change often, so every answer records the doc page and the date it was read. The decisions (D0, D1…) are in `DATABRICKS_DECISIONS.md`, next to this file. This roadmap keeps the open questions; once one is decided, it points to its decision.

This is a portfolio project on Databricks Free Edition: its limits are accepted, and "prod" is not a real production environment (D3).

## What is already known (from the docs, read 2026-12-13)

- **Free Edition** ([limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations), updated 2026-11-16). It is serverless only, with one SQL warehouse (2X-Small), at most 5 concurrent job tasks, one workspace and one metastore. It allows up to 3 Databricks Apps, which stop 24 h after a start, update or redeploy, and one Lakebase project with scale-to-zero. Outbound internet is limited to trusted domains. Exceeding the quota shuts compute down for the rest of the day, in extreme cases for the rest of the month; the data is kept. It may not be used commercially, and an inactive account may be deleted.
- **dbt v2** ([upgrading to v2](https://docs.getdbt.com/docs/dbt-versions/core-upgrade/upgrading-to-v2)). `pip install dbt` gives the free distribution, a self-contained binary (D0). Databricks is supported, with a token or native OAuth. v2 is stricter:
  - unknown configs, YAML keys and vars fail at parse time;
  - `--models` is gone;
  - seeds may infer types that v1 read as text;
  - `config.get()` no longer reads `meta`;
  - SQLFluff is not natively compatible: it works only through the v1 templater. `dbt lint` replaces it (D21).
- **Packages** (the [dbt package hub](https://hub.getdbt.com/), read 2026-12-13):
  - `dbt_utils` is marked v2 compatible from its `require-dbt-version` only: the hub has not run its parse check. The latest is 1.4.2; we use 1.4.1.
  - The metaplane fork of `dbt_expectations` (the one we use), 0.10.10: verified for v2 by dbt, and its parse check passed.
  - Elementary supports Fusion from 0.20, as a beta ([Elementary and dbt Fusion](https://docs.elementary-data.com/oss/integrations/dbt-fusion)). On the hub, 0.26.1 is v2 compatible from its `require-dbt-version` only: the parse check has not been run. Tests that end in `error` are not recorded, an accepted gap (D13).
  - `dbt_constraints` does not support Databricks: its [README](https://github.com/Snowflake-Labs/dbt_constraints) lists Snowflake, PostgreSQL, Oracle, Redshift, BigQuery and Vertica only. It is dropped (D10).

## Phase 0: Foundations (no data yet)

Goal: a new repo and a Databricks workspace that a local container can reach.

Decided: the repo, carried over whole (D1), the environments as catalogs (D3), bundles (D4), managed tables (D5), Airflow's own database (D6), the dbt extension (D14), no dbterd (D15), the dev container (D18), dbt's default schema names, `dev.dw_silver` (D19), `dbt lint` (D21), dbt v2 from `requirements-dbt.in` (D24).

Questions:
1. **Repo.** Decided: everything carries over and is slimmed down as the migration goes (D1).
2. **Auth from the local machine.** The secret is kept in `.env` (D26). One identity for dev and prod is acceptable (D3). From the docs (read 2026-12-13):
   - **Personal access token:** "legacy"; "Databricks recommends using OAuth instead of PATs". Lifetime set per token, revoked after 90 days unused ([PAT](https://docs.databricks.com/aws/en/dev-tools/auth/pat), updated 2026-12-09). Accepted by the CLI (`DATABRICKS_TOKEN`, [env vars](https://docs.databricks.com/aws/en/dev-tools/auth/env-vars)), the Airflow provider (the connection's password, [Databricks connection](https://airflow.apache.org/docs/apache-airflow-providers-databricks/stable/connections/databricks.html)) and dbt v2 ([Databricks setup](https://docs.getdbt.com/docs/core/connect-data-platform/databricks-setup), updated 2026-12-09).
   - **OAuth M2M, a service principal:** recommended; each token lasts an hour, a secret up to two years ([OAuth M2M](https://docs.databricks.com/aws/en/dev-tools/auth/oauth-m2m), updated 2026-12-02). Accepted by the CLI (`DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET`, never together with `DATABRICKS_TOKEN`) and the Airflow provider (`service_principal_oauth: true`). dbt v2's page documents no `client_id`/`client_secret` keys, only a "Service Principal token", browser OAuth and OIDC federation.
   - **Free Edition:** its pages say nothing about tokens or service principals; it has "No access to the account console or account-level APIs", where service principals are normally added ([limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations), updated 2026-11-16).
   - **The owner prefers OAuth M2M, the recommended way** (2026-12-13), and it is tried first: can a service principal and its OAuth secret be created on Free Edition, and do dbt v2, the CLI and the Airflow provider all accept it? If any of it fails, the owner decides then what replaces it; a PAT is the one method all three tools document.
3. **What a Free Edition user may create.** Catalogs, schemas, volumes and grants, deployed by a bundle (D4)? Do schemas and volumes take grants in the bundle, as catalogs do? Tables with `appendOnly`, on its SQL warehouse (D5)?
4. **Local toolchain.**
   - **The compose:** the warehouse's Postgres, `postgres-init`, the published port and the user files mount go (D8). Airflow gets a Postgres service of its own, taken from Airflow's documented compose (D6). The webapps' container leaves until Phase 8 (D17).
   - **The pipeline image:** dbt v2 comes in through `requirements-dbt.in` and its lock (D24). The Databricks provider replaces psycopg in the DAG code (D34).
   - **The dev container stays (D18)**, the one place that holds the images' tool versions, with Claude Code inside. It changes:
     - it loses `depends_on: postgres`, `psql` and the `PG*` variables: it talks to Databricks over the internet, as the pipeline does;
     - it loses the user files mount (D8), and the `work-in-progress` volume in Phase 8;
     - it gains the Databricks CLI, for bundles;
     - extensions: dbt Power User becomes the official dbt extension (D14), the Postgres client becomes Databricks' VS Code extension, SQLFluff is replaced by `dbt lint` (D21), and dbterd goes (D15).
   - **The dbt extension (D14):** it is pointed at the image's dbt v2 with its `dbt.fusionPath` setting. Does it lint, or is `dbt lint` run on its own?
5. **Cost guard.** How much warehouse time does one load use, and does a day of development stay under the fair-use quota? Dev and prod share the quota (D3).

Done when: `databricks bundle deploy -t dev` creates the dev catalog, its schemas and the landing volume of `plants_batches` (`dev.dw_landing.plants_batches`, D8), and `dbt debug` (v2) connects to the SQL warehouse from both the dev container and the Airflow container.

## Phase 1: Walking skeleton

Goal: a trivial path from Airflow to dbt v2 to Databricks, so the plumbing is proven before any domain logic.

- A DAG runs `dbt build` on one model and one seed, in the `publish` pool, with its own target and state folder.
- `setup_warehouse` runs the DDL (bronze and `ctl_loads`, D5) and then the setup build, in the catalog and schemas the bundle made (D20).
- **Elementary spike (D13).** One model and Elementary 0.26.1 on dbt v2 and Databricks. The model has three tests:
  - a `not_null_with_context` test that passes;
  - one that fails;
  - one that errors;
  - one that is skipped.

  Check: are they all in `elementary_test_results`? Does the failing one have its rows, with `row_id`, in `test_result_rows`? Are `dbt_invocations` and `dbt_tests` filled by the on-run-end hook? Is the erroring one missing, as the docs say? Is the skipped one recorded? Today `ctl_failures__load` reports skips, and the docs do not say whether Fusion records them (D13).

Questions: Does dbt v2 still take its target and log paths from `DBT_TARGET_PATH` and `DBT_LOG_PATH`, so the role folders of D23 (`setup-build`, `load`, `interactive`) carry over, and does the dbt extension write to `interactive`? How long does a cold serverless warehouse take to start, and does a DAG task need a timeout or retry for it? `dbt build` stays, for its tests, though Databricks does not cascade a view's drop (D11).

## Phase 2: One dataset, bronze to silver: `plants_batches` (D2)

Goal: `load_dataset` works for one dataset, through `ingest`, `audit` and `publish`, and refuses a bad file.

Decided: files go straight into the landing volume (D8) and stay there (D27); ingest's work runs on Databricks, orchestrated by Airflow (D27); `refused_at_ingest` and the header and loaded-before checks stay (D27); ids are given by the pipeline, never by the source, and `load_id` is uuid v7 from Python (D22); bronze is written first, then the `landed` row, with no transaction (D30). Possible simplification: ingest as SQL on the warehouse (S1).

Questions:
1. **Reading the file.** Ingest runs on Databricks (D27): SQL on the warehouse or a serverless job? S1 proposes SQL. How are the header check and the sha256 check done there? The DAG takes `dataset` and `file_name`, and `ingest` builds the path into the dataset's volume, refusing a name that is not a bare file name (D8). Does `read_files` take its path as a bound parameter?
2. **Into bronze.** Every value must arrive as text, and each row's place in the file must be kept. `INSERT … SELECT FROM read_files(...)`, with each row's `row_id` given at ingest (D22). There is no transaction around it (D30). If it does not work, the owner decides what replaces it (D27).
3. **Atomicity.** Decided (D30): bronze first, then the `landed` row. A `landed` row never exists without its rows, and rows without a `landed` row are never read.
4. **`row_id` (D22).** Decided: Databricks' `uuid()` in the `INSERT`. `load_id` stays uuid v7 from Python. Stored as `STRING`. The Databricks DDL carries a comment next to `row_id`, so the reason is not lost: it needs no order, only to be unique across every bronze table, new on every arrival and never changed; v7 on Postgres only kept the primary key's index compact; v4's one cost is that a lookup by `row_id` alone reads the whole table (D22).
5. **Postgres-only SQL to translate.**
   - `cast_select`: timestamptz with an unambiguous zone, empty string and `n.a` mean null, and the decimal separator is `.`. On Databricks that means ANSI mode and `try_cast`, and the `TIMESTAMP` type (an instant). The session is UTC, the data's assumed zone `Europe/Amsterdam`, added explicitly by `cast_select` (D31).
   - `is_selected_load`.
   - `unique_key_index` is dropped (D11).
   - `INHERITS` goes: each bronze table declares the load metadata columns, and `ctl_failures__rows` takes `load_record_number` from its own union of bronze (D33).
6. **Silver.** Decided (D32): `merge` on `unique_key`. The replaced-row warning stays a test on staging, and its count stays in the published row's `state_description`.
7. **Tests.** Do the custom generic tests and `materialization_test` parse under v2's strict mode?

Done when: a good file goes from `landed` to `accepted` to `published`, a bad file is refused and stays in bronze, and silver is unchanged.

## Phase 3: Control plane and failure feedback

Goal: `ctl_loads`, `ctl_loads__current` and the `ctl_failures` views (rows, load, ingest) work as they do today.

Observability means a complete, deterministic record of every test result of every run (D7). It comes from Elementary, as today (D13), checked first by the Phase 1 spike. The failure views translate from Postgres SQL (`jsonb`, `?`, `::`) to Databricks SQL. If tests that end in `error` are still not recorded, their loads are refused without a reason in `state_description`, which is accepted (D13).

Done when: a refused load has the same `state_description` and failure views as today, and every test result of every run can be queried afterwards.

## Phase 4: Gold for `plants_batches`, with its refs and seeds

Goal: `dim_plants_batches`, and the refs, seeds and dimensions it needs, are on Databricks with their keys.

Proposed (D10): gold's keys are Unity Catalog's informational PK/FK constraints, declared by dbt v2 model contracts. `dbt_constraints` (no Databricks support) and `restore_keys` are dropped. `refresh_gold` is expected to go (D16): without OpenMetadata, with keys that need no adding back, and with `publish` rebuilding gold, nothing needs it.

Question: does dbt v2 create `primary_key` and `foreign_key` constraints on Databricks from a contract? dbt's [constraints](https://docs.getdbt.com/reference/resource-properties/constraints) page (read 2026-12-13) lists only `not null` and `check` for Databricks. A spike on one gold model settles it. If it does not, the owner decides what to do.

Done when: gold builds with its keys declared in Unity Catalog, and nothing needs `refresh_gold`.

## Phase 5: Second dataset, and the adding-a-dataset guide proven

Goal: `journal_entries` is added by following `docs/ADDING_A_DATASET.md`, with the guide corrected for Databricks wherever it turns out wrong. A new dataset now also adds its landing volume to the bundle (D8). That includes the `reading_status` rules and `local_date` as the business key.

Questions: Gold reduces journal entries' precision to `numeric(4,2)` and truncates `date_time` to the second: check the `DECIMAL` and timestamp behaviour. Does the date spine in `fct_journal_entries__daily` still work? Does any gold model take a day from a `TIMESTAMP`, which in the UTC session gives the UTC day, instead of `local_date` (D31)?

## Phase 6: Dev/prod and releases

Goal: the git flow (`main`, `dev`, `feature-*`, `hotfix-*`, tags) maps onto the dev and prod catalogs (D3), and the bundle deploys each (D4). `reset_database` becomes a reset of the dev catalog (D11). Prod builds still come from git tags only. The two Airflow stacks, dev and prod, stay; one stack for both catalogs is a possible simplification for after the migration (S2).

## Phase 7: Readers

Goal: Excel and Power BI read gold through Databricks SQL. There is no OpenMetadata (D16): Unity Catalog is the catalog and holds the lineage.

The ERD of gold's star schema comes from Catalog Explorer (D15), drawn from the PK/FK constraints declared in Unity Catalog (D10). Check that it shows gold's star, and that keys which are declared but not enforced appear in it.

What the readers take from the keys (read 2026-12-13):
- **Power BI, "Publish to Power BI"** from Catalog Explorer: "Foreign key relationships are preserved in the published dataset" ([publish to the Power BI service](https://docs.databricks.com/aws/en/partners/bi/power-bi/service)). It needs Power BI Premium, Premium Per User or a Fabric capacity, Entra ID, and the XMLA endpoint set to read-write. Whether it works from Free Edition is not stated.
- **Power BI Desktop** and the Power Query connector: their pages say nothing about keys or relationships.
- **Excel:** no Databricks page found yet.

Power BI is Power BI Desktop only (D25): "Publish to Power BI" and its capacity are out.

Questions: Do Power BI Desktop and Excel import relationships from Unity Catalog's keys?

## Phase 8 (later): Webapps as Databricks Apps on Lakebase

Until this phase the webapps don't work, and loads are tested with files placed by hand (D17).

Goal: the NiceGUI webapps run as Databricks Apps, with their state in the Lakebase project. The bundle declares the Apps and the project (D4). Constraints: 3 apps, a 24 h auto-stop, one Lakebase project, and OAuth tokens that expire after an hour, so the connection pool has to refresh them.

A walk's work in progress and its submission become rows in Lakebase, and there is no CSV any more (D8). Ingest copies a submission into bronze from the Lakebase database, registered in Unity Catalog as a read-only catalog. A "done" button starts the load from ingest to publish; how the app reaches the local Airflow is decided in this phase (D28 holds one idea, not accepted). The loaded-before check is a hash of the submission's rows, in `ctl_loads.content_hash` (D27).
