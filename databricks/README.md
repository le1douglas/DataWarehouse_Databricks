# Setting up an environment in Databricks

Once per environment, `dev` first, then `prod`. Both live in one workspace, each in its own catalog.

| Step | `dev` | `prod` |
|---|---|---|
| Before you start | the owner | the owner |
| 1. Create the catalog | the owner, in the UI | the same |
| 2. Grant the catalog | the owner, in the SQL editor | the same |
| 3. Deploy the bundle | the dev container | GitHub |
| 4. Check the connection | the dev container | not needed |
| 5. Make the tables | the dev container | GitHub |
| 6. Start the web apps | the dev container | GitHub |
| 7. Connect Excel and Power BI | the owner, on Windows | the same |

For `prod`, GitHub runs steps 3, 5 and 6 at each release: see [Prod's deploy](#prods-deploy). Nothing on `prod` is run from the dev container.

## Before you start

1. **Make two service principals**, `dev` and `prod` (Settings > Identity and access > Service principals), and an OAuth secret for each. A secret is shown only once.
2. **Make the group** `cultivation_team` (Settings > Identity and access > Groups), with **Consumer access** only. Its members can open prod's web apps.
3. **Replace this workspace's values with yours:**

| Value | Where |
|---|---|
| The workspace's host | `databricks.yml`, `.github/workflows/ci.yml` and `deploy.yml`, `docker/.env` |
| The SQL warehouse | its name in `databricks.yml`, its HTTP path in `docker/.env` |
| `dev`'s application ID | `docker/.env`, `.github/workflows/ci.yml` |
| `prod`'s application ID | `databricks.yml` (`run_as` and `root_path`), `.github/workflows/deploy.yml` |
| `dev`'s secret | `docker/.env`, and `DATABRICKS_CLIENT_SECRET` in the GitHub environment `dev` |
| `prod`'s secret | `DATABRICKS_CLIENT_SECRET` in the GitHub environment `prod` |

`docker/.env` is a copy of `docker/.env.example`, filled in. Then run `docker/setup_dev.cmd` on Windows, and open the repo in the dev container.

## 1. Create the catalog

**Catalog** > **Create catalog**, named `dev` or `prod`, type **Standard**, with **Use default storage**. The bundle cannot do this on Free Edition.

## 2. Grant the catalog

In the SQL editor, with your email and the service principals' application IDs. Select every statement before **Run selected**.

```sql
-- dev
GRANT ALL PRIVILEGES ON CATALOG dev TO `<owner's email>`;
GRANT ALL PRIVILEGES ON CATALOG dev TO `<dev application ID>`;
GRANT MANAGE ON CATALOG dev TO `<dev application ID>`;
REVOKE ALL PRIVILEGES ON CATALOG dev FROM `account users`;

-- prod: the owner only reads, and uploads files
GRANT USE SCHEMA, SELECT, READ VOLUME, WRITE VOLUME ON CATALOG prod TO `<owner's email>`;
GRANT ALL PRIVILEGES ON CATALOG prod TO `<prod application ID>`;
GRANT MANAGE ON CATALOG prod TO `<prod application ID>`;
REVOKE ALL PRIVILEGES ON CATALOG prod FROM `account users`;
```

`MANAGE` is not part of `ALL PRIVILEGES`: `setup_warehouse` needs it to grant the web apps their access.

## 3. Deploy the bundle

It creates the schemas, the volumes, the jobs, the web apps' database and their app, stopped.

```bash
cd /usr/app/databricks
databricks bundle deploy -t dev
```

**After the first deploy, register the web apps' database**, so the jobs can read it. In the UI: **Catalog** > **Create a catalog**, type **Lakebase Postgres** > **Autoscaling**.

| Field | `dev` | `prod` |
|---|---|---|
| Catalog name | `webapps_dev` | `webapps_prod` |
| Project | `webapps-dev` | `webapps-prod` |
| Branch | `main` | `main` |
| Database | `databricks_postgres` | `databricks_postgres` |

Then grant it, in the SQL editor:

```sql
GRANT USE CATALOG, USE SCHEMA, SELECT ON CATALOG webapps_dev TO `<dev application ID>`;
GRANT USE CATALOG, USE SCHEMA, SELECT ON CATALOG webapps_prod TO `<prod application ID>`;
```

## 4. Check the connection

It ends with `All checks passed!`:

```bash
dbt debug --connection
```

## 5. Make the tables

```bash
databricks bundle run -t dev setup_warehouse
```

It makes every table and view, and the web apps' tables, checks and grants. It keeps the data already loaded. After a seed or a model changes: deploy, run it again, then do step 6 again.

To empty `dev` and start over, run `reset_database` instead. **It deletes every loaded row, file and draft, for good.**

Run one of the two at a time, and start no load meanwhile.

## 6. Start the web apps

```bash
databricks bundle run -t dev webapps
```

It prints the app's address. From stopped it takes about 4 minutes, and Free Edition stops it again after 24 hours: the same command restarts it. The very first start reports "No command to run", then goes on by itself.

## 7. Connect Excel and Power BI

Both sign in as a third service principal, `analytics`, which reads gold only. It serves `dev` and `prod` alike, as Power BI keeps one sign-in per SQL warehouse.

1. **Make the service principal** `analytics`, with **Databricks SQL access** only. Give it a secret with the scope `sql` at **Full access**: Power BI refuses a narrower one. Keep both in `docker/.env`.
2. **Grant it gold**, and the same for `prod` and `prod.prod_gold`:

   ```sql
   GRANT USE CATALOG ON CATALOG dev TO `<analytics application ID>`;
   GRANT USE SCHEMA, SELECT ON SCHEMA dev.dev_gold TO `<analytics application ID>`;
   ```

3. **Excel:** install the Databricks ODBC driver, and add a User DSN in *ODBC Data Sources (64-bit)*:

   | Field | Value |
   |---|---|
   | Data Source Name | `databricks_analytics` |
   | Host, port | the workspace's host, without `https://`; `443` |
   | Database | empty |
   | Thrift Transport | HTTP, with the SQL warehouse's HTTP path |
   | SSL | enabled |
   | Mechanism | OAuth 2.0, client credentials, with `analytics`' application ID and secret, scope `sql` |

   Then open `analytics/report.xlsx` and refresh it.
4. **Power BI Desktop:** open `analytics/report.pbip`, put your host and HTTP path in its query `Gold`, and refresh. Sign in with **Client credentials**, `analytics`' application ID and secret.

In both reports, the Power Query parameter `Environment` picks `dev` or `prod`. The file keeps the value it was saved with: check it before you share one.

To add a table to the Power BI report, connect with **Default catalog** and **Database** left empty, or the fact tables fail to load.

## Prod's deploy

A pushed `v*` tag starts `.github/workflows/deploy.yml`:

1. It checks that the tag is on `main`.
2. **It waits for the owner's approval:** in GitHub, **Actions** > the run > **Review deployments**.
3. It deploys the bundle, runs `setup_warehouse`, and starts the web apps.

The GitHub environment `prod` must have the owner as its required reviewer. A failed step stops the rest, and nothing is rolled back: fix the cause and **Re-run failed jobs**, or make a new release if the fix is in the code.

A deploy fails rather than drop a schema or a volume of `prod`.

## When something goes wrong

### A column added to a table

`create_tables.sql` never changes a table that exists. Add the column by hand in each catalog, with `alter table … add column`, before the deploy: until then CI and prod's deploy fail, and name the column. On `prod`, the owner first grants themselves `MODIFY` on the table.

### "The endpoint has been disabled"

The web apps' database can be found disabled after about a day without a connection. Only the owner can enable it, with the CLI signed in as themselves (bash; `webapps-prod` for prod's):

```bash
databricks auth login --host <workspace host> --profile owner
databricks postgres update-endpoint projects/webapps-dev/branches/main/endpoints/primary spec.disabled \
  --json '{"spec": {"disabled": false}}' --profile owner
```

### The web apps lost their access

An app that was deleted and made again, or that had the database taken out of its `resources`, loses its rights. Run `setup_warehouse` again.

### A secret ran out

A secret lasts two years at most, one year for those made from 2027-03-15, and Databricks deletes one unused for 90 days. Make a new one and replace it everywhere it is written: `dev`'s and `prod`'s in [Before you start](#before-you-start), `analytics`' in `docker/.env`, the DSN and Power BI.
