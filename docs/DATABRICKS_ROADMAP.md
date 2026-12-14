# Databricks migration: roadmap

The warehouse moves from Postgres to Databricks Free Edition, in a repo of its own. dbt moves from Core 1.x to v2 (the Fusion engine), still run locally and orchestrated by a local Airflow (D0). The rules stay as they are: bad data never reaches silver, bronze is append-only, and gold is where the modeling happens.

The plan builds up in phases. Each phase ends with something that runs end to end, and each one opens with questions that are answered from the vendor's docs before any code is written. Databricks and dbt v2 both change often, so every answer records the doc page and the date it was read. The decisions (D0, D1…) are in `DATABRICKS_DECISIONS.md`, next to this file. This roadmap keeps the open questions; once one is decided, it points to its decision.

This is a portfolio project on Databricks Free Edition: its limits are accepted, and "prod" is not a real production environment (D3).

## Handoff (for a new session)
Read this section, then **Progress** below, then the decisions a step names. The owner lets the migration run without a stop after each step (2026-12-14), except: stop when a decided assumption breaks, when only an undocumented workaround is left, and after each phase, for a handoff.

**Next: Phase 3**, the control plane. Translate the `ctl_failures` views (`data_build_tool/models/control/`: `ctl_failures` (ephemeral), `__rows`, `__load`, `__ingest`) from Postgres SQL (`jsonb`, `->>`, `?`, `::`, `distinct on`) to Databricks SQL, without `brnz_load_metadata_columns` (D33) and without `load_record_number` (D37); then add them to the `setup` selector (`data_build_tool/selectors.yml`). Then the Airflow side that reads them: `airflow/dags/utils/control/sql/audit_results.sql` (the state descriptions) and `airflow/dags/utils/failures_feedback/` (`failures_report.py`, `lineage.py`, `sql/`, still psycopg). Phase 3 is done when a refused load has its `state_description` and failure views as before, and `report_failures` succeeds, so a published load's run ends green. What Elementary records on dbt v2 is in D13 (the Phase 1 spike): errors and skips included.

**How to work** (all from the dev container, on `dev`):
- Docs first, the vendor's page and its date in the docs; a probe in `dev` only to fill a gap. No decision codes or phase numbers in code or comments.
- A DAG run: `curl -s -X POST "$AIRFLOW_API_URL/dags/<dag>/dagRuns" -H 'Content-Type: application/json' -d '{"logical_date":null,"conf":{...}}'`, then poll `/dagRuns/<id>` and `/dagRuns/<id>/taskInstances` (the id url-encoded). No sign-in. A load: `conf` `{"dataset":"plants_batches","file_name":"<file>"}`.
- A file into the landing volume: `databricks fs cp <file> dbfs:/Volumes/dev/dw_landing/plants_batches/<file>`. Test files already there: `claude_test_good.csv`, `_bad.csv`, `_replace.csv` (loaded; the good one is refused as loaded before). A new test needs a file with new bytes.
- A query: `dbt show --inline "select ... from {{ ref('...') }}"` (`--limit -1` for all rows), or `databricks api post /api/2.0/sql/statements` with the warehouse id from `DATABRICKS_SQL_WAREHOUSE_HTTP_PATH`.
- The DAGs' Python against the warehouse, from the dev container: `AIRFLOW_CONN_DATABRICKS_DEFAULT` is set only in the scheduler; build it from `docker/compose.yaml`'s `x-databricks-env` with the environment's variables, then `/opt/venvs/airflow/bin/python` with `DatabricksSqlHook(catalog="dev")`.
- dbt by hand writes to the `interactive` folder; the setup build is `dbt build --selector setup`, or the DAG `setup_warehouse`. Mind the warehouse's quota: a load is about 2 minutes, the setup build 2 to 3.
- Docker is the owner's, on Windows: a compose or image change needs them to run `docker\02_setup_dev.cmd`.
- Commits on `feature-databricks-migration`, no co-author line; ruff on the Python (`ruff check`, `ruff format`).

## Progress
Updated as each step is done. A phase is done when its "Done when" is met.

- **Phase 0, done (2026-12-14).**
  - Question 1, the repo: done. The new repo holds the full history, with the git standards pointed at it (D1, D35).
  - Question 2, sign-in: the service principal and its secret exist, in `.env` and `.env.prod` with the host and the warehouse's HTTP path (2026-12-14, D36). dbt v2 signs in with them (`auth_type: oauth`, `client_id`, `client_secret`), checked with `dbt debug --connection` (2026-12-14, D36).
  - Question 3, what Free Edition allows: done. Catalogs, schemas, volumes and their grants can be created, as the service principal, and `appendOnly` refuses updates and deletes (2026-12-14, D4, D5).
  - Question 4, the local toolchain: read in the docs (2026-12-14); the workspace's SQL editor replaces the Postgres client. Step 1, the compose, done: Airflow's own Postgres, no warehouse Postgres, no user files mount, no webapps service, the Databricks variables passed on and written by `01_setup_env.ps1`. Step 2, the pipeline image, done (2026-12-14): dbt 2.0.19 in `requirements-dbt.in`, the Databricks profile (`auth_type: databricks_cli`, the catalog from `DBT_CATALOG`), `dbt_constraints` out, SQLFluff's venv out, the Databricks provider in (7.23.0, from Airflow's constraints). Checked in a throwaway container on the base image: the `dbt` package's build downloads the binary's `manylinux_2_28` wheel from dbt's CDN and checks its sha256, so the pin holds the binary; `dbt deps` installs into `packages-install-path`. The runtime stage's `dbt parse` fails until the project is migrated; dev's images do not build it. dbt v2's `deps` writes `package-lock.yml` on every run, so the `dbt-packages` stage copies it in, never bind mounts it. The dev images are built and the dev stack is up (2026-12-14, `02_setup_dev.cmd` without `setup_warehouse`); from here Claude Code works inside the dev container.
    - (a) `dbt debug --connection`, done (2026-12-14): `auth_type: databricks_cli` fails (dbt asks for a token); `auth_type: oauth` with `client_id` and `client_secret` connects, now in the profile (D36). On its first run dbt v2 downloads the Databricks driver (32 MB) into `~/.cache/com.getdbt/adbc/<platform>/` (here `x86_64-manylinux_2_17-linux-gnu/libadbc_driver_databricks-0.21.0.dev+dbt0.21.15.so`), outside the image, so every new container downloads it again. Kept that way (owner, 2026-12-14): the driver is fetched at run time, and a load that is a new container's first dbt run fails if `public.cdn.getdbt.com` cannot be reached, an accepted risk. The version cannot drift: each dbt version names the one driver it fetches, so it moves only with the dbt lock. The documented way to hold it in an image is `dbt system install-drivers` ([system](https://docs.getdbt.com/reference/commands/system)), which fetches every platform's driver at once (12 drivers, 534 MB) and takes no flags; the cache's folder is not documented, so keeping only the Databricks file would be a workaround.
    - (b) Step 3, the dev container, done (2026-12-14): the Databricks CLI 1.31.0 from its release archive, checked against its sha256 (the archive's line in the release's `SHA256SUMS`), and signed in as the service principal from the environment (`databricks current-user me`, run from the archive in the old container); out go `psql`, the `POSTGRES_IMAGE` build arg, the SQLFluff extension and its settings, dbterd and its port forward, dbt Power User and the Postgres client; in comes the dbt extension `dbtLabsInc.dbt`, with `dbt.dbtPath` at `/opt/venvs/dbt/bin/dbt`. That is the `dbt` package's Python script, not a binary (the engine is the extension module `dbt/_core.abi3.so`), but it has `dbt lsp`, the language server the extension starts. The docs name the setting `dbt.fusionPath` ([configure](https://docs.getdbt.com/docs/configure-dbt-extension), updated 2026-09-11), but extension 0.132.0 declares `dbt.dbtPath` and ignores the other: on the first rebuild it downloaded its own dbt 2.0.14 into `~/.local/bin` (it still chose the image's 2.0.19). The server's linter, `dbt.lsp.linter.enabled`, is off by default, so `dbt lint` and `dbt format` run on their own. Checked after the second rebuild: the extension downloads nothing and detects only the image's dbt; it starts its language server only once a file under `data_build_tool/` is open (at startup it looks for `dbt_project.yml` at the workspace root only and logs "Skipping non-dbt workspace"), then compiles the project (53 models, 3 seeds) as `databricks` and signs in with the profile's OAuth, despite `samuelcolvin.jinjahtml`. It writes its `target/` and `logs/` into `data_build_tool/` (gitignored), not the `interactive` folder: D23, Phase 1. It sends usage events and error logs to dbt Labs (Amplitude, Datadog) while VS Code's own `telemetry.telemetryLevel` allows it: kept on (owner, 2026-12-14).
    - Warehouse checks run from the dev container (`dbt show --inline`, or the CLI's `databricks api post /api/2.0/sql/statements`); the owner uses the workspace's SQL editor, and wants to hear if that way of checking turns out hard. Breaking changes are expected while the migration goes: the warehouse only needs to work enough for checks (owner, 2026-12-14).
  - Question 5, cost guard: settled without a measurement. The owner expects Free Edition's fair-use quota to be enough for the migration's work, so it is not measured up front; mind the warehouse time anyway (2026-12-14).
  - The bundle (`databricks_bundle/databricks.yml`, D4), written and validated for dev and prod (2026-12-14): the six `dw_` schemas of dbt and `dw_landing` with the `plants_batches` volume, `prevent_destroy` in prod, no grants, no deployment mode. Its first deploy failed: the bundle cannot create a catalog on default storage, so the owner creates `dev` and `prod` in the UI and grants the service principal `ALL PRIVILEGES` on each (D4).
    - The owner created `dev` and `prod` in the UI (2026-12-14). `databricks bundle deploy -t dev` created the seven schemas and `dev.dw_landing.plants_batches`, owned by the service principal; a second plan changes nothing. `dbt debug --connection` passes from the dev container. Prod is not deployed until Phase 6.
    - The catalogs' grants, done (2026-12-14): `ALL PRIVILEGES` to `account users` and to the service principal, on `dev` and `prod` (D4), read back with `databricks grants get catalog`. The steps for an environment are in `databricks_bundle/README.md`.
    - `dbt debug --connection` passes in the Airflow container too (`airflow-scheduler`, run by the owner on Windows, 2026-12-14).
- **Phase 1, done (2026-12-14).**
  - The walking skeleton is `setup_warehouse` itself (2026-12-14): `check_connection`, then `create_tables` (the DDL of bronze and `ctl_loads`, `airflow/dags/utils/warehouse_setup/sql/create_tables.sql`, through the Databricks provider's `DatabricksSqlOperator`, in the `publish` pool), then the setup build. The `setup` selector holds only what runs on Databricks: Elementary's tables, the seeds and the `ref_` views; each folder of models joins it once translated. Run by hand from the dev container in `dev`: the DDL twice (the second run a no-op) and the setup build, 60 nodes, all green. Two translations: a seed's `column_types` take `string`, not `text`, and `generate_series` became `explode(sequence(...))`.
  - Airflow's connection `databricks_default` is `AIRFLOW_CONN_DATABRICKS_DEFAULT` in `x-databricks-env`, JSON built from the env file's Databricks lines (`service_principal_oauth`, the `http_path` in its extra); checked from the dev container with `DatabricksSqlHook`. `DBT_CATALOG` moved to `x-airflow-env`: a DAG reads it when parsed, and the dag-processor has no dbt variables.
  - Answers: dbt v2 reads `DBT_ENGINE_TARGET_PATH` and `DBT_ENGINE_LOG_PATH` ([logs](https://docs.getdbt.com/reference/global-configs/logs), updated 2026-12-10), now in the compose; it still reads v1's `DBT_TARGET_PATH` and `DBT_LOG_PATH` (tried, 2026-12-14), which its docs no longer name. The role folders carry over: the DAGs pass `--target-path` and `--log-path`. The warehouse's session time zone is `Etc/UTC` (D31). A stopped warehouse answers in about 6 s (`dbt debug --connection`, 5.7 s): no timeout or retry for it. The warehouse is the "Serverless Starter Warehouse", 2X-Small, auto-stop 10 min.
  - Elementary spike (dbt 2.0.19, Elementary 0.26.1, 2026-12-14), better than D13 feared: a passing, a failing, an erroring and a skipped test are all in `elementary_test_results`, the error with the database's message in `test_results_description`, the skip as "Skipped due to upstream failure". The failing test's rows are in `test_result_rows`, as JSON with `row_id`. `dbt_invocations`, `dbt_run_results` and `dbt_tests` are filled by the on-run-end hook. A test that fails skips the models after it, as a refused load needs. Seen: Elementary's hooks run on every command, `dbt show` too (3 to 11 s each).
  - `setup_warehouse` through Airflow, done (2026-12-14, `02_setup_dev.cmd` after the dev stack was rebuilt): two runs, both green; the last `check_connection` 2 s, `create_tables` 3 s, `setup_build` 2 min 20 s (60 success, the 2 known seed warnings), its target and logs in `/dbt-state/dev/setup-build/`. The setup script prints nothing while it waits for the run.
  - Open, minor: whether the dbt extension writes to `interactive` now that the dev container has the `DBT_ENGINE_*` variables (D23). Checked the next time it compiles the project.
- **Phase 2, done (2026-12-14).**
  - Question 1, reading the file, read in the docs and probed in `dev` with a throwaway file (2026-12-14). Docs: [read_files](https://docs.databricks.com/aws/en/sql/language-manual/functions/read_files) (updated 2026-11-10), [file metadata column](https://docs.databricks.com/aws/en/ingestion/file-metadata-column) (updated 2026-09-11), [CSV](https://docs.databricks.com/aws/en/query/formats/csv) (updated 2026-12-11), [parameter markers](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-parameter-marker) (updated 2026-09-11), [sha2](https://docs.databricks.com/aws/en/sql/language-manual/functions/sha2) (updated 2026-09-11).
    - Works: the path as a bound parameter, `read_files(:path, ...)`. `sha2(content, 256)` over `format => 'binaryFile'` gives the file's sha256, the same as `sha256sum`. `format => 'csv', header => true, inferColumnTypes => false, multiLine => true` gives the header's names as columns and every value as a string, a quoted value with a line break included. An empty field reads as null, not `''`; staging makes both null.
    - Needs an option: a doubled quote inside a quoted value is read raw unless `escape => '"'` (the CSV reader's default escape is a backslash). The options are on the DataFrameReader page, not `read_files`'.
    - A file whose name starts with `_` (or `.`) reads as empty: Spark skips it as hidden. Ingest refuses such a name.
    - **No row position:** `_metadata` has six fields, no `row_index` (`FIELD_NOT_FOUND` on the warehouse), and no page documents the order `read_files` returns rows in. Splitting the decoded file into lines (`posexplode(split(decode(content, 'UTF-8'), '\n'))`) numbers lines, not rows: a quoted value with a line break splits its row. `load_record_number` therefore has no documented SQL source, which S1 and D27 leave to the owner.
    - Decided (owner, 2026-12-14): a row's place is the source's to give (D37). `load_record_number` leaves bronze's load metadata, and ingest is SQL on the warehouse (S1).
  - Built (2026-12-14): `ingest` is SQL on the warehouse (`airflow/dags/utils/ingestion/`): first the file's bytes (`read_files` as `binaryFile`: `sha2`, `is_valid_utf8`, its first line, parsed as the header), then the loaded-before and header checks, then one `INSERT … SELECT FROM read_files(...)` into bronze, with `row_id` from `uuid()`, then the `landed` row (D30). The path, the load_id and the schema are bound parameters; the table and column names are bronze's own, quoted. A refusal is told by `read_files`' error class: `CF_PATH_DOES_NOT_EXIST_FOR_READ_FILES` (no file) and `FAILED_READ_FILE` (a row with more or fewer fields than the header, read with `FAILFAST`); any other error fails the task. `load_dataset` takes `file_name` (D8), and `landing.py` refuses an empty name, a `/` or `\`, a glob character (`* ? [ ] { }`: `read_files` takes its path as a pattern) and a leading `_` or `.`. The Airflow code uses the provider's `DatabricksSqlHook` (D34), named `:parameters`, no transaction.
  - Translated: `cast_select` (`try_cast`, the zone check with `rlike`), `is_selected_load` (the var checked to be a uuid), `stg_plants_batches` (raw regex literals, `$1` back references), the staging yml's types (`string`, `int`), `select 1` in the generic tests' `exists`, silver's `merge` (D32) without `unique_key_index` (D11), `ctl_loads__current` (`qualify row_number()`, ordered by `recorded_at`), `ctl_loads`' SQL (an `INSERT … SELECT` guarded by the current state, then a read back). The setup selector adds `stg_plants_batches`, `slvr_plants_batches` and `ctl_loads__current`.
  - Done when, met (2026-12-14, through Airflow in `dev`, test files `claude_test_*.csv` in `dev.dw_landing.plants_batches`): a good file went `landed`, `accepted`, `published`, its quoted values, CRLF line ends and dd/mm/yyyy dates read as meant; a bad file was `refused`, its rows stay in bronze, silver unchanged, each failing test in Elementary; the same file again, a name with a `/` and a missing file were `refused_at_ingest`, each with its reason; a file with a published `pp_number` replaced its row through `merge`, and `warn_overwritten_rows` warned.
  - Left for later phases: `report_failures` fails on every load, so every run ends failed, and `accepted`, `refused` and `published` have no description, until the `ctl_failures` views are translated (Phase 3). `publish` leaves gold out (`--exclude path:models/gold`) until gold is (Phase 4). `refresh_gold` still imports `restore_keys` (Phase 4). Phase 5's timestamps: Databricks will not cast a time without seconds, such as `2026-12-01T10:00Z`, which Postgres did. An unclosed quote is not refused at ingest: `read_files` reads the rest of the file into one value, and the data tests refuse the row.
  - pandas left `requirements-airflow.in`; the lock still holds it, through the Databricks provider and its SQL connector, so no image changed.
- **Phase 3, in progress.**
- **Phases 4 to 8:** not started.

## To review (owner)
Risks and consequences of how the migration turned out, for the owner to look at (2026-12-14). Not steps of the plan: each stays until the owner settles it.

1. **A row's place is the source's job (D37).** Bronze no longer numbers rows. The webapps, on Databricks Apps (Phase 8), must send their own row number as a column, and their failure highlighting must read it instead of `load_record_number`. A hand-uploaded file's failures name a `row_id` and a value, never "row 12".
2. **Ingest's refusals hang on two Databricks error names.** `CF_PATH_DOES_NOT_EXIST_FOR_READ_FILES` (no file) and `FAILED_READ_FILE` (a row with the wrong number of fields) tell a bad file from a failed warehouse. Renamed in a Databricks update, a bad file would fail the task instead of being refused with its reason: nothing lost, a worse message. An unclosed quote is not refused at ingest at all: the data tests catch the row.
3. **The bundle manages less than planned, and the grants are broad (D4).** The catalogs are made by hand in the UI, once each; the bundle only manages what is inside them. `account users` holds `ALL PRIVILEGES` on `dev` and `prod`: revisit before anyone else joins the account. Open for Phase 6: how `reset_database` brings back schemas that are the bundle's, which Airflow cannot deploy.
4. **Nothing in Databricks keeps a load's states from being written twice.** Postgres had a key and transactions; Databricks enforces neither. `ctl_loads` stays right only because loads run one at a time (`max_active_runs=1`, the `publish` pool of one slot). Parallel loads would need a redesign first. `appendOnly` still stops an update or a delete by mistake.
5. **Elementary on dbt v2 is beta (D13).** It records more than its docs promised, errors with their message included, so a refused load keeps its reason. Repeat the four-test spike (pass, fail, error, skip) on every dbt or Elementary upgrade.
6. **dbt v2 relies on undocumented behaviour (D36, Phase 0).** It signs in with profile keys its docs do not list (`client_id`, `client_secret` with `auth_type: oauth`), and downloads its Databricks driver at run time. Every dbt upgrade starts with `dbt debug --connection`, and a new container needs `public.cdn.getdbt.com`.
7. **Gold's keys are the biggest open risk (D10, Phase 4).** dbt's docs do not confirm that dbt v2 declares primary and foreign keys on Databricks. The ERD, dropping `refresh_gold`, and Power BI's relationships depend on it. If the spike fails, the owner decides what replaces it.

Temporary, not a decision: until Phase 3 every load's run ends failed, even a published one (`report_failures`), and until Phase 4 `publish` leaves gold out. Read nothing into a run's state until then.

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

Decided: the repo, carried over whole (D1), the environments as catalogs (D3), bundles, the catalogs made in the UI (D4), managed tables (D5), Airflow's own database (D6), the dbt extension (D14), no dbterd (D15), the dev container (D18), dbt's default schema names, `dev.dw_silver` (D19), `dbt lint` (D21), dbt v2 from `requirements-dbt.in` (D24), sign-in as a service principal (D36).

Questions:
1. **Repo.** Decided: everything carries over and is slimmed down as the migration goes (D1).
2. **Auth from the local machine.** Decided: OAuth M2M with a service principal, created in the Free Edition workspace, its secret in `.env` (D36, D26). The CLI (`DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET`) and the Airflow provider (`service_principal_oauth: true`, [Databricks connection](https://airflow.apache.org/docs/apache-airflow-providers-databricks/stable/connections/databricks.html)) document it. dbt v2 accepts `client_id` and `client_secret` with `auth_type: oauth`, which its docs do not show (`dbt debug --connection`, 2026-12-14).
3. **What a Free Edition user may create.** Done (2026-12-14), checked in the workspace with a throwaway catalog. The service principal may create catalogs (no storage location needed), schemas, volumes and their grants, and schemas and volumes take `grants` in the bundle as catalogs do (D4). `appendOnly` works on the SQL warehouse: it refuses updates, deletes, `TRUNCATE`, `INSERT OVERWRITE` and `CREATE OR REPLACE`, so bronze's DDL is `CREATE TABLE IF NOT EXISTS`. It still allows `DROP` and turning the property off, a guard against accidents only (D5).
4. **Local toolchain.**
   - **The compose:** the warehouse's Postgres, `postgres-init`, the published port and the user files mount go (D8). Airflow gets a Postgres service of its own, taken from Airflow's documented compose (D6). The webapps' container leaves until Phase 8 (D17).
   - **The pipeline image:** dbt v2 comes in through `requirements-dbt.in` and its lock (D24). The Databricks provider replaces psycopg in the DAG code (D34).
   - **The dev container stays (D18)**, the one place that holds the images' tool versions, with Claude Code inside. It changes:
     - it loses `depends_on: postgres`, `psql` and the `PG*` variables: it talks to Databricks over the internet, as the pipeline does;
     - it loses the user files mount (D8), and the `work-in-progress` volume in Phase 8;
     - it gains the Databricks CLI, for bundles;
     - extensions: dbt Power User becomes the official dbt extension (D14), the Postgres client goes (the workspace's SQL editor instead), SQLFluff is replaced by `dbt lint` (D21), and dbterd goes (D15).
   - **The dbt extension (D14):** it is pointed at the image's dbt v2 with its `dbt.dbtPath` setting (`dbt.fusionPath` in the docs, not in extension 0.132.0). It does not lint unless `dbt.lsp.linter.enabled` is on, off by default, so `dbt lint` is run on its own.
   - **Read in the docs (2026-12-14):**
     - **dbt v2's package** ([upgrading to v2](https://docs.getdbt.com/docs/dbt-versions/core-upgrade/upgrading-to-v2), updated 2026-12-10; [PyPI `dbt`](https://pypi.org/project/dbt/)): `dbt` 2.0.19 (2026-12-10), Python >=3.10, Linux listed. On PyPI it is a 3.3 kB source distribution, no wheels, so what pip installs fetches the binary itself; and "on first run, dbt downloads adapter drivers from the dbt Labs CDN and caches them locally". The lock pins the package, not the binary or the drivers. To check when it is built: where the binary and the driver cache land, so the image holds them and a container start downloads nothing.
     - **No Postgres in v2:** its adapters are BigQuery, Databricks, Redshift, Snowflake, ClickHouse (beta), Spark and DuckDB. The project cannot parse on v2 until its profile is Databricks' and `dbt_constraints` (D10) is out of `packages.yml`. The runtime stage's `dbt parse` and the `dbt-packages` stage's `dbt deps` move with the dbt swap, in one step.
     - **`dbt lint`** ([lint](https://docs.getdbt.com/reference/commands/lint), updated 2026-12-10): SQLFluff's rule codes, configured by the nearest `.sqlfluff` (which must set `templater = dbt`), and it never connects to the platform. `dbt format` formats with the same file's LT rules.
     - **The dbt extension** ([about](https://docs.getdbt.com/docs/about-dbt-extension), updated 2026-10-30; [configure](https://docs.getdbt.com/docs/configure-dbt-extension), updated 2026-09-11): id `dbtLabsInc.dbt`. Its docs mention live error detection, not whether it lints or formats, so `dbt lint` and `dbt format` are run on their own. It does not support remote sessions over SSH; dev containers are not mentioned, so a try in the dev container settles it. It has no setting for target or log paths, only `dbt.environmentVariables` (D23, Phase 1).
     - **dbt v2's Databricks profile** ([Databricks setup](https://docs.getdbt.com/docs/local/connect-data-platform/databricks-setup), updated 2026-12-09): `auth_type` is `databricks_cli`, `oauth` (browser), `env-oidc` or `file-oidc`, and the catalog is `database`. Still no `client_secret` (D36). `databricks_cli` may read the CLI's `DATABRICKS_CLIENT_ID` and `DATABRICKS_CLIENT_SECRET`, which the page does not say: the `dbt debug` tries it first.
     - **The Databricks CLI** ([install](https://docs.databricks.com/aws/en/dev-tools/cli/install), updated 2026-12-08): on Linux, the install script, which takes no version, or a release archive. The archive pins it: `databricks_cli_<version>_linux_amd64.tar.gz` from the [releases](https://github.com/databricks/cli/releases), checked against the published `SHA256SUMS`. Latest 1.31.0 (2026-12-10). No pip package is documented.
     - **Databricks' VS Code extension** ([install](https://docs.databricks.com/aws/en/dev-tools/vscode-ext/install), updated 2026-12-07): it needs a workspace with at least one cluster, and "Databricks SQL warehouses are not supported". Free Edition is serverless only, so it cannot replace the Postgres client as a place to query the warehouse. Decided (owner, 2026-12-14): the workspace's own SQL editor, in the browser, replaces it, and the Postgres client goes with no extension in its place. Reconsidered if checks made from the dev container turn out hard that way.
     - **The Airflow provider** ([PyPI](https://pypi.org/project/apache-airflow-providers-databricks/)): Airflow 3.4.0's constraints for Python 3.14 pin `apache-airflow-providers-databricks` 7.23.0 and `databricks-sql-connector` 4.8.0, so its version comes from the constraints file, as the others' do. psycopg stays as the driver of Airflow's own database (`apache-airflow[postgres]`).
5. **Cost guard.** How much warehouse time does one load use, and does a day of development stay under the fair-use quota? Dev and prod share the quota (D3).

Done when: with the dev catalog created in the UI (D4), `databricks bundle deploy -t dev` creates its schemas and the landing volume of `plants_batches` (`dev.dw_landing.plants_batches`, D8), and `dbt debug` (v2) connects to the SQL warehouse from both the dev container and the Airflow container.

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
