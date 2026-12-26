# Setting up an environment in Databricks

The manual setup of a new workspace, once per environment, `dev` and `prod`. How the code is laid out is in `docs/CODING_STANDARDS.md` (The Databricks jobs), and why it is done this way in `docs/DATABRICKS_DECISIONS.md`.

| Step | Who | `dev` | `prod` |
|---|---|---|---|
| 1. Create the catalog | the owner | the workspace's UI | the same |
| 2. Grant the catalog | the owner | the workspace's SQL editor | the same, before the first release |
| 3. Deploy the bundle | | the dev container, `databricks bundle deploy` | GitHub, on a release's tag, once the owner approves |
| 4. Check the connection | the dev container | `dbt debug` | none: the first `setup_warehouse` shows it |
| 5. Make the tables | | the dev container, the job `setup_warehouse` | GitHub, after its deploy |
| 6. Start the web apps | | the dev container, `databricks bundle run webapps` | GitHub, after `setup_warehouse` |
| 7. Connect the readers | the owner | the UI, the grants from the dev container, then Windows | the UI, the SQL editor, then Windows |

`dev`'s steps 3, 5 and 6 are also run by CI, on each pull request into `main` (`.github/workflows/ci.yml`), so a release is tried on `dev` first.

Prod is never deployed or run from the dev container: the dev container signs in as `dev`, which has no right on `prod`, and the bundle refuses its deploy (step 3). The owner's part is steps 1 and 2, the approval of each release, and prod's sign-in in GitHub (Prod's deploy, below).

## Before step 1: the identities and the workspace's own values

Each environment's pipeline runs as a service principal of its own, `dev` and `prod`, made by the owner (Settings > Identity and access > Service principals > **Manage** > **Add service principal** > **Add new**). Each has an OAuth secret (its page > **Secrets** > **Generate secret**), shown only once.

A new workspace has its own host, SQL warehouse and application IDs. The ones written here are the current workspace's. They are also in:

| Value | Where |
|---|---|
| The workspace's host | `databricks.yml` (both targets), `.github/workflows/deploy.yml`, `docker/.env` |
| The SQL warehouse | `databricks.yml` finds it by its name, `Serverless Starter Warehouse`; its HTTP path is in `docker/.env` |
| `dev`'s application ID and secret | `docker/.env` |
| `prod`'s application ID | `databricks.yml` (`run_as` and `root_path`), `.github/workflows/deploy.yml` |
| `prod`'s secret | GitHub, the environment `prod`'s secret `DATABRICKS_CLIENT_SECRET` |
| `analytics`' application ID and secret (step 7) | `docker/.env`, the DSN, Power BI |

## 1. Create the catalog (the UI)

The bundle cannot do this: on Free Edition's default storage, only the UI or SQL can create a catalog.

1. In the left sidebar, click **Catalog**.
2. Click **Create catalog**, or **+** and then **Create a catalog**.
3. **Catalog name:** `dev` (or `prod`), lowercase.
4. Type: **Standard**. Storage: **Use default storage**, with no location.
5. Click **Create**. Skip the optional next steps: the grants are step 2.

## 2. Grant the catalog (the SQL editor)

Two identities on each catalog, by name:
- **The owner, all privileges on `dev`:** uploading files to the landing volumes and querying every layer. On `prod`, reading and uploading only: `USE SCHEMA`, `SELECT`, `READ VOLUME` and `WRITE VOLUME`, on the catalog, so on every schema, table and volume in it, those a later release makes too. Owning the catalog is not enough: its owner may grant on what is in it, but has no right on a schema prod's service principal owns, and every schema is its ([ownership](https://docs.databricks.com/aws/en/data-governance/unity-catalog/manage-privileges/ownership)).
- **The environment's service principal, all privileges and `MANAGE`:** the pipeline's. `MANAGE`, which `ALL PRIVILEGES` does not include, lets `setup_warehouse` give the web apps' identity its part of the catalog. Each environment has its own: `dev`'s is named `dev`, `prod`'s `prod`. The UI's grant dialog does not offer a service principal by name: in SQL it is named by its application ID, in backticks.

`account users` gets nothing: it covers the web apps' identity and anyone added later. A new catalog may come with it, so the statements take it off.

The web apps' identity needs no grant by hand: `setup_warehouse` gives it all it has in the catalog, silver and the volume `control.webapps_tests` (`src/setup_warehouse/grant_webapps/grant_webapps.sql`), each time it runs.

In the left sidebar, click **SQL Editor**, open a new tab, pick the SQL warehouse, paste the statements for the catalog, select all of them and click **Run selected** (Ctrl+Shift+Enter):

```sql
-- dev
GRANT ALL PRIVILEGES ON CATALOG dev TO `<the owner's email>`;
GRANT ALL PRIVILEGES ON CATALOG dev TO `fd6e9cac-141a-43f7-bf1f-8fca7bd0e81b`;
GRANT MANAGE ON CATALOG dev TO `fd6e9cac-141a-43f7-bf1f-8fca7bd0e81b`;
REVOKE ALL PRIVILEGES ON CATALOG dev FROM `account users`;

-- prod
GRANT USE SCHEMA, SELECT, READ VOLUME, WRITE VOLUME ON CATALOG prod TO `<the owner's email>`;
GRANT ALL PRIVILEGES ON CATALOG prod TO `aa8818db-1d3c-4c63-bf82-75712d79be23`;
GRANT MANAGE ON CATALOG prod TO `aa8818db-1d3c-4c63-bf82-75712d79be23`;
REVOKE ALL PRIVILEGES ON CATALOG prod FROM `account users`;
```

A grant that already exists changes nothing, so running them again is harmless. To check: **Catalog**, the catalog, the **Permissions** tab, which lists no `account users`.

No service principal is a workspace admin (Settings > Identity and access > Service principals), nor needs a right of its own on the SQL warehouse: the workspace's group `users` can use it.

The people who enter data open `webapps-prod` through the group `cultivation_team`, which the owner creates once, before the first release that grants it (Settings > Identity and access > Groups > Add group), with **Consumer access** only: no workspace, no SQL editor, no catalog. The bundle can't create a group: it only gives the group `CAN_USE` on the app, in prod's target (`databricks.yml`). A person is added to the group, never granted on the app one by one. `webapps-dev` is the admins' alone.

## 3. Deploy the bundle (the dev container)

It creates the schemas (`bronze`, `silver`, `gold`, `seeds`, `control`, `elementary`, `landing`, each with the environment's prefix; `elementary` stays empty) and one landing volume per dataset, the volume `control.webapps_tests`, owned by the service principal, the jobs (`resources/`, their code in `src/`, and the dbt project, uploaded with them), and the web apps as a Databricks App, stopped (step 6). It can be done while a load runs: each deploy is a new read-only folder (`sync_mode: immutable`), and a run keeps the code it started with.

The prefix is each target's `name_prefix` in `databricks.yml`, `[dev] ` or `[prod] `: a schema is `dev_bronze` or `prod_bronze`, a job `[dev] <name>` or `[prod] <name>`, and the volumes keep their names, in `dev_landing` or `prod_landing`. Dev is also in development mode (`mode: development`), so only the service principal `dev` can deploy it: the mode wants the deployer's name in the prefix.

From this folder:

Dev's from the working copy, whatever the branch:

```bash
cd /usr/app/databricks
databricks bundle deploy -t dev
databricks bundle plan -t dev      # after a deploy: nothing to add, change or delete
```

Prod's is refused from the dev container: only prod's own service principal may deploy it (`run_as` in `databricks.yml`), and only GitHub signs in as it (Prod's deploy, below).

Prod's schemas and volumes have `prevent_destroy`: a deploy that would drop one, such as a volume removed from `resources/warehouse.volumes.yml`, fails instead.

A new dataset adds its volume to `resources/warehouse.volumes.yml`, then a deploy.

### The web apps' catalog (the owner, the UI, after the first deploy)

`ingest` reads a web app's rows from the web apps' Lakebase database, registered in Unity Catalog as a read-only catalog: `webapps_dev` or `webapps_prod`. The owner registers it once per environment, after the deploy that made the Lakebase project (`resources/webapps.database.yml`), as registering creates a catalog, which only the owner can (step 1).

1. In the left sidebar, click **Catalog**, then **+** and **Create a catalog**.
2. **Catalog name:** `webapps_dev` (or `webapps_prod`).
3. Type: **Lakebase Postgres**, then **Autoscaling**.
4. **Project:** `webapps-dev` (or `webapps-prod`), **branch:** `main`, **database:** `databricks_postgres`.
5. Click **Create**.

Then, in the SQL editor, the environment's service principal reads it, and the last statement lists the web apps' tables, once step 5 has made them:

```sql
-- dev
GRANT USE CATALOG, USE SCHEMA, SELECT ON CATALOG webapps_dev TO `fd6e9cac-141a-43f7-bf1f-8fca7bd0e81b`;
SHOW TABLES IN webapps_dev.webapps;

-- prod
GRANT USE CATALOG, USE SCHEMA, SELECT ON CATALOG webapps_prod TO `aa8818db-1d3c-4c63-bf82-75712d79be23`;
SHOW TABLES IN webapps_prod.webapps;
```

**A disabled compute.** Registering, or the web apps, may fail with "Endpoint … is disabled" or "The endpoint has been disabled. Enable it using the API and retry": a project's compute can be found disabled after about a day without a connection, cause unknown. The UI has no switch for it: the owner enables it with the CLI, signed in as themselves (`databricks auth login --host https://dbc-8b830ee2-a067.cloud.databricks.com --profile owner`, once), here in PowerShell on Windows (in bash, `--json '{"spec": {"disabled": false}}'`):

```powershell
databricks postgres update-endpoint projects/webapps-prod/branches/main/endpoints/primary spec.disabled --json '{\"spec\": {\"disabled\": false}}' --profile owner
databricks postgres get-endpoint projects/webapps-prod/branches/main/endpoints/primary --profile owner
```

`webapps-dev` for dev's. `get-endpoint` then shows `"disabled": false`; `IDLE` is a compute asleep, woken by the next connection.

## Prod's deploy (GitHub)

Steps 3, 5 and 6 of `prod`, in that order, are one run of `.github/workflows/deploy.yml`, started by a pushed `v*` tag (`docs/GIT_STANDARDS.md`, release-to-prod and merge-hotfix):
1. **The tag is checked:** a commit on `main`'s own line, a release or a hotfix, or the run stops before anything else.
2. **The owner approves it:** the run waits on the GitHub environment `prod`, whose only reviewer is the owner, and administrators cannot skip it. In the repository's **Actions** tab, open the run, then **Review deployments**. Nothing reaches the secret before.
3. **The bundle from the tag:** `bundle validate`, a check that the tables have the columns of `create_tables.sql` (below), a `bundle plan` in the log, then `bundle deploy`, which stops rather than drop anything (`prevent_destroy`).
4. **`setup_warehouse`**, which fails while a load runs, before it changes anything: the new tables and models, and the web apps' grants.
5. **The web apps:** their new code on the app, `webapps-prod`, which shows the tag as its version.

A step that fails stops the ones after it, and nothing is rolled back. Once its cause is fixed outside the code, **Re-run failed jobs** starts again from the first step, as each can run twice. A fix in the code is a new release.

**A column added to a table.** `create_tables.sql` makes a table once and never changes it, so a column added there needs an `alter table … add column` in each catalog, by hand, or `ingest` refuses every delivery that has it. `.github/scripts/check_table_columns.py` compares the two, on `dev` in CI and on `prod` before the deploy, and fails, with nothing changed, naming the column. On `prod` the owner alters the table before approving the release (a table of the service principal's: the owner first grants themselves `MODIFY` on it), then re-runs the failed jobs if the check had failed. It reads the names of the columns, not their types.

The sign-in is prod's service principal, `prod` (`aa8818db-1d3c-4c63-bf82-75712d79be23`, written in the workflow), with an OAuth secret: the environment `prod`'s secret `DATABRICKS_CLIENT_SECRET`. A secret lasts at most two years, one from 2027-03-15: before it ends, the owner generates a new one (Settings > Identity and access > Service principals > `prod` > Secrets) and replaces the environment's. Free Edition gives no way to sign in without a secret.

## 4. Check the connection (dev)

dbt's from the dev container, which is dev's (`DBT_CATALOG=dev`). It ends with `All checks passed!`:

```bash
dbt debug --connection
```

Prod has no dbt of its own to check with: its jobs sign in inside Databricks, and the first run of `setup_warehouse` (step 5) shows that they work.

## 5. Make the tables (the job `setup_warehouse`)

It creates every relation of the warehouse, empty: the tables Python writes (bronze's and `ctl_loads`), then the seeds and every dbt model, then the web apps' checks of a draft into the volume `control.webapps_tests`. It also makes the web apps' tables in their own database (Lakebase), and gives their app its rights on them, on silver and on that volume: run it before the web apps' first use, and run the web apps again after it, as they read the checks when they start. In a catalog that has them already it keeps the loaded data. From this folder, after the deploy:

```bash
databricks bundle run -t dev setup_warehouse
```

Run it again after a seed or a model changes: deploy first, as the job runs the deployed copy of the dbt project.

Dev only, the job `reset_database` deletes every file of the landing volumes, empties the web apps' tables in Lakebase but their settings, and drops every table and view of the `dev_` schemas, then does what `setup_warehouse` does. All loaded data is lost, bronze and `ctl_loads` too; the schemas and the landing volumes stay, empty. A deleted file or draft cannot be brought back: keep a copy of one you need. The settings a person chose in the web apps stay:

```bash
databricks bundle run -t dev reset_database
```

Both fail at once while a run of `load_dataset` is queued or running. They do not see a load started after that check, nor each other: run one at a time, and start no load meanwhile.

## 6. Start the web apps (the app `webapps`)

The web apps run as the app `webapps-dev` (`resources/webapps.app.yml`). A deploy uploads their code but does not run it. From this folder, after the deploy:

```bash
databricks bundle run -t dev webapps
```

It puts the uploaded code on the app and prints its address, and starts the app first when it is stopped: about 4 minutes from stopped, half a minute when it runs. Free Edition stops it 24 hours after a start; the same command starts it again. Its very first start reports a failed deployment, "No command to run", then deploys again by itself.

It needs the tables of step 5. An app deleted and made again has a new service principal: run `setup_warehouse` again, which gives it its rights.

Never take the database out of the app's `resources` to change something else: Databricks then drops the app's role in it, and its rights with it, until `setup_warehouse` runs again.

Its log: `databricks apps logs webapps-dev`.

## 7. Connect the readers (the owner)

Excel, through the Databricks ODBC driver, and Power BI Desktop read gold, and nothing else, as a service principal of their own, `analytics`, the same on `dev` and `prod`. Not as the owner: the owner owns the catalogs, and no grant narrows an owner's rights. One for both, not one per environment: Power BI Desktop keeps one sign-in per SQL warehouse, by its hostname and HTTP path, and both catalogs are on the same warehouse, so a file of `dev` and one of `prod` cannot sign in as two identities. Each report is one file, in `analytics/` (`report.xlsx`, `report.pbix`), reading either catalog: its Power Query parameter `Environment`, `dev` or `prod`, names the catalog, and a query `Gold` builds the schema from it, which every table's query reads. Nothing else names an environment.

1. **The service principal** (the UI): Settings > Identity and access > Service principals > **Manage** > **Add service principal** > **Add new**, named `analytics`. Its entitlements: **Databricks SQL access** only, **Workspace access** off. Copy its **Application ID**: `8409257b-661e-4fdc-a7f7-9db3ea72d341`, kept in `docker/.env` as `ANALYTICS_DATABRICKS_CLIENT_ID`. It needs no right of its own on the SQL warehouse: the group `users` can use it.
2. **Its secret** (the same page): the service principal > **Secrets** > **Generate secret**, a lifetime of 730 days (the most until 2027-03-15; 365 from then), the scope `sql` at the access level **Full access**. One secret, for the DSN and for Power BI. Power BI asks for the scope `sql` and cannot be told otherwise, so a secret at **Restricted query** (`sql:restricted-query`) is refused there ("Scopes 'sql' are not assigned to the client … the client has scope(s) [sql:restricted-query]"), though the DSN works with it. Full access still reads gold only: the grants allow nothing else. Scopes cannot be changed once a secret is made.
   - Copy the secret: it is shown only once. The owner keeps it in `docker/.env`, as `ANALYTICS_DATABRICKS_CLIENT_SECRET`, which no container reads.
   - Databricks deletes a secret that goes unused for 90 days, so readers left that long without a refresh lose their sign-in. Before its lifetime ends, generate a new one with the same scope, put it in the DSN, in Power BI and in `docker/.env`, then delete the old one.
3. **Its grants**, with its application ID in backticks. `dev`'s from the dev container (`databricks api post /api/2.0/sql/statements`), as `dev`'s service principal has `MANAGE` on it; `prod`'s in the SQL editor, by the owner, as nothing else can grant on it. `reset_database` keeps the schemas, so their grants too:

   ```sql
   -- dev
   GRANT USE CATALOG ON CATALOG dev TO `8409257b-661e-4fdc-a7f7-9db3ea72d341`;
   GRANT USE SCHEMA, SELECT ON SCHEMA dev.dev_gold TO `8409257b-661e-4fdc-a7f7-9db3ea72d341`;

   -- prod
   GRANT USE CATALOG ON CATALOG prod TO `8409257b-661e-4fdc-a7f7-9db3ea72d341`;
   GRANT USE SCHEMA, SELECT ON SCHEMA prod.prod_gold TO `8409257b-661e-4fdc-a7f7-9db3ea72d341`;
   ```

   Select both before **Run selected**: **Run** runs only the statement the cursor is in. A `SELECT` on the schema covers its tables of now and later, so the tables every build makes again stay readable. To check: **Catalog**, `prod`, its **Permissions** tab (`USE CATALOG`), then `prod_gold`'s (`USE SCHEMA` and `SELECT`). Without the second statement, the navigator lists gold's tables but reading one fails with "PERMISSION_DENIED: User does not have USE SCHEMA on Schema 'prod.prod_gold'".
4. **The DSN** (Windows, *ODBC Data Sources (64-bit)*, driver 2.14.0): a User DSN, **Add**, the Databricks ODBC driver. One for both catalogs: every query names its catalog in full.
   - **Data Source Name:** `databricks_analytics`.
   - **Host(s):** `dbc-8b830ee2-a067.cloud.databricks.com`. **Port:** `443`. **Database:** empty: every query names its catalog and schema in full.
   - **Thrift Transport:** HTTP, which turns on **HTTP Options**: HTTP Path `/sql/1.0/warehouses/9990abb5ee1aace1`, the SQL warehouse's. **SSL Options:** **Enable SSL**.
   - **Mechanism:** OAuth 2.0. **OAuth Options:** the client credentials flow (`Auth_Flow` 1), Client ID the application ID, Client Secret the secret (step 2), and the scope `sql`, the secret's own. A scope the secret does not have is refused ("Scopes '…' are not assigned to the client").
   - No catalog: the dialog has no field for it, and every query names `dev.dev_gold` or `prod.prod_gold` in full.
   - Click **Test**, then **OK**.
5. **The parameter `Environment`**, in Excel and in Power BI alike: the Power Query Editor > Home > **Manage Parameters** > **New Parameter**, named `Environment`, type **Text**, **Suggested Values** a list of `dev` and `prod`, **Default Value** `prod`. To switch: its **Current Value**, then **Close & Load** in Excel, **Refresh** in Power BI (Home > **Transform data** > **Edit parameters**). The file keeps the value it was saved with: check it before a file is shared.
6. **Excel** (`analytics/report.xlsx`): SQL sent as written, through the DSN.
   - **`Gold`**, the schema's name, a blank query (Home > **New Source** > **Other Sources** > **Blank Query**), loaded as **Only Create Connection** (**Close & Load To…**), as it is not a table:

     ```powerquery
     let
         Gold = Environment & "." & Environment & "_gold"
     in
         Gold
     ```

   - **Each table's query** names its table after `Gold`, its rows ordered, as a table has no order of its own. The daily sheet's:

     ```powerquery
     let
         Source = Odbc.Query(
             "dsn=databricks_analytics",
             "select * from " & Gold & ".fct_journal_entries__daily order by local_date desc, room"
         )
     in
         Source
     ```

   - The first refresh, and the first after each switch, asks to approve the native query: its text changed. `Gold` being text, not a source, mixing it with the DSN raises no privacy-level error (`Formula.Firewall`).
   - Refresh, and check the sheet against the web apps' last loads.
7. **Power BI Desktop** (2.143.878.0 or later, `analytics/report.pbix`). The sign-in is saved by Power BI on the PC, for the hostname and HTTP path, not in the file: one for both catalogs.
   - **Get data** > **More…** > **Databricks** (not Azure Databricks). The warehouse's Connection details offer a `.pbids` file for Power BI: it fills in only the hostname and the HTTP path, so it is not needed.
   - **Server Hostname:** `dbc-8b830ee2-a067.cloud.databricks.com`, no `https://`, no `/` at the end. **HTTP Path:** `/sql/1.0/warehouses/9990abb5ee1aace1`.
   - **Advanced Options:** **Default catalog** and **Database** left empty. Filled in (`prod`, `prod_gold`), the navigator starts inside the schema, and a fact, which Power BI follows to its dims through its foreign keys, fails with "The key didn't match any rows in the table. Key= Name=prod"; a dim, which has none, loads. **Native query** empty: only tables picked in the navigator come with their relationships. **Implementation** `2.0 - ADBC`, the rest as it is.
   - **Data Connectivity mode:** **Import**: gold is read once per refresh. DirectQuery would wake the SQL warehouse at each click.
   - **Client credentials:** the application ID and the secret (step 2). When Power BI does not ask, it reuses a saved sign-in: File > Options and settings > Data source settings > Global permissions > the hostname > **Clear Permissions**, then connect again.
   - **Navigator:** `prod` > `prod_gold`, then the tables. Then, in **Transform data**, each query made to read `Gold` in place of the catalog and the schema the navigator wrote in:
     - **`Gold`**, a blank query (Home > **New Source** > **Blank Query**), its **Enable load** off (right-click):

       ```powerquery
       let
           Source = DatabricksMultiCloud.Catalogs("dbc-8b830ee2-a067.cloud.databricks.com", "/sql/1.0/warehouses/9990abb5ee1aace1", null),
           Catalog = Source{[Name=Environment,Kind="Database"]}[Data],
           Gold_Schema = Catalog{[Name=Environment & "_gold",Kind="Schema"]}[Data]
       in
           Gold_Schema
       ```

     - **Each table's query**, its table only:

       ```powerquery
       let
           dim_absolute_positions_Table = Gold{[Name="dim_absolute_positions",Kind="Table"]}[Data]
       in
           dim_absolute_positions_Table
       ```

   - The relationships come with the navigator's first load, and stay through a switch: both catalogs have the same tables and columns. **Update or delete relationships when refreshing data** stays off (File > Options and settings > Options > Current file > Data Load).
   - To check: View > **Query Dependencies** shows every table under `Gold`, and **Data source settings** > **Data sources in current file** one source, the hostname.

To check that it reads gold only: a query on `prod.prod_silver` through `databricks_analytics` is refused.
