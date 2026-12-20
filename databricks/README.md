# Setting up an environment in Databricks

How a catalog, `dev` or `prod`, is made ready for the pipeline: once per environment, and again only in a new workspace. Why it is done this way is in `docs/DATABRICKS_DECISIONS.md`.

| Step | Who | `dev` | `prod` |
|---|---|---|---|
| 1. Create the catalog | the owner | the workspace's UI | the same |
| 2. Grant the catalog | the owner | the workspace's SQL editor | the same, before the first release |
| 3. Deploy the bundle | | the dev container, `databricks bundle deploy` | GitHub, on a release's tag, once the owner approves |
| 4. Check the connection | the dev container | `dbt debug` | none: the first `setup_warehouse` shows it |
| 5. Make the tables | | the dev container, the job `setup_warehouse` | GitHub, after its deploy |
| 6. Start the web apps | | the dev container, `databricks bundle run webapps` | GitHub, after `setup_warehouse` |

Prod is never deployed or run from the dev container: the dev container signs in as `dev`, which has no right on `prod`, and the bundle refuses its deploy (step 3). The owner's part is steps 1 and 2, the approval of each release, and prod's sign-in in GitHub (Prod's deploy, below).

## 1. Create the catalog (the UI)

The bundle cannot do this: on Free Edition's default storage, only the UI or SQL can create a catalog.

1. In the left sidebar, click **Catalog**.
2. Click **Create catalog**, or **+** and then **Create a catalog**.
3. **Catalog name:** `dev` (or `prod`), lowercase.
4. Type: **Standard**. Storage: **Use default storage**, with no location.
5. Click **Create**. Skip the optional next steps: the grants are step 2.

## 2. Grant the catalog (the SQL editor)

Two identities on each catalog, by name:
- **The owner, all privileges on `dev`:** uploading files to the landing volumes and querying every layer. On `prod` the owner has no grant of their own and needs none: the owner made the catalog, so owns it, and an owner has every right on what it owns. Day to day the owner only reads `prod`, and uploads a file to a landing volume only for a load by hand: a convention, which nothing enforces (owner, 2026-12-20).
- **The environment's service principal, all privileges and `MANAGE`:** the pipeline's. `MANAGE`, which `ALL PRIVILEGES` does not include, lets `setup_warehouse` give the web apps' identity its part of the catalog. Each environment has its own: `dev`'s is named `dev`, `prod`'s `prod`. The UI's grant dialog does not offer a service principal by name: in SQL it is named by its application ID, in backticks.

`account users` gets nothing: it covers the web apps' identity and anyone added later. A new catalog may come with it, so the statements take it off.

The web apps' identity needs no grant by hand: `setup_warehouse` gives it all it has in the catalog, its landing volumes and `ref_rooms` (`src/setup_warehouse/grant_webapps/grant_webapps.sql`), each time it runs. None comes from the app's resources: Databricks gives those only when no wider grant covers them at that moment.

In the left sidebar, click **SQL Editor**, open a new tab, pick the SQL warehouse, paste the statements for the catalog, select all of them and click **Run selected** (Ctrl+Shift+Enter):

```sql
-- dev
GRANT ALL PRIVILEGES ON CATALOG dev TO `<the owner's email>`;
GRANT ALL PRIVILEGES ON CATALOG dev TO `fd6e9cac-141a-43f7-bf1f-8fca7bd0e81b`;
GRANT MANAGE ON CATALOG dev TO `fd6e9cac-141a-43f7-bf1f-8fca7bd0e81b`;
REVOKE ALL PRIVILEGES ON CATALOG dev FROM `account users`;

-- prod
GRANT ALL PRIVILEGES ON CATALOG prod TO `aa8818db-1d3c-4c63-bf82-75712d79be23`;
GRANT MANAGE ON CATALOG prod TO `aa8818db-1d3c-4c63-bf82-75712d79be23`;
REVOKE ALL PRIVILEGES ON CATALOG prod FROM `account users`;
```

A grant that already exists changes nothing, so running them again is harmless. To check: **Catalog**, the catalog, the **Permissions** tab, which lists no `account users`.

No service principal is a workspace admin (Settings > Identity and access > Service principals), nor needs a right of its own on the SQL warehouse: the workspace's group `users` can use it.

The people who enter data open `webapps-prod` through the group `cultivation_team`, which the owner creates once, before the first release that grants it (Settings > Identity and access > Groups > Add group), with **Consumer access** only: no workspace, no SQL editor, no catalog. The bundle can't create a group: it only gives the group `CAN_USE` on the app, in prod's target (`databricks.yml`). A person is added to the group, never granted on the app one by one. `webapps-dev` is the admins' alone.

## 3. Deploy the bundle (the dev container)

It creates the schemas (`bronze`, `silver`, `gold`, `seeds`, `control`, `elementary`, `landing`, each with the environment's prefix) and one landing volume per dataset, owned by the service principal, the jobs (`resources/`, their code in `src/`, and the dbt project, uploaded with them), and the web apps as a Databricks App, stopped (step 6). It can be done while a load runs: each deploy is a new read-only folder (`sync_mode: immutable`), and a run keeps the code it started with.

The prefix is each target's `name_prefix` in `databricks.yml`, `[dev] ` or `[prod] `: a schema is `dev_bronze` or `prod_bronze`, a job `[dev] <name>` or `[prod] <name>`, and the volumes keep their names, in `dev_landing` or `prod_landing`. Dev is also in development mode (`mode: development`), so only the service principal `dev` can deploy it: the mode wants the deployer's name in the prefix.

From this folder:

Dev's from the working copy, whatever the branch:

```bash
cd /usr/app/databricks
databricks bundle deploy -t dev
databricks bundle plan -t dev      # after a deploy: nothing to add, change or delete
```

Prod's is refused from the dev container: only prod's own service principal may deploy it (`run_as` in `databricks.yml`), and only GitHub signs in as it (Prod's deploy, below).

Prod's schemas and volumes have `prevent_destroy`: a deploy that would drop one, such as a volume removed from `databricks.yml`, fails instead.

A new dataset adds its volume to `databricks.yml`, then a deploy.

## Prod's deploy (GitHub)

Steps 3, 5 and 6 of `prod`, in that order, are one run of `.github/workflows/deploy.yml`, started by a pushed `v*` tag (`docs/GIT_STANDARDS.md`, release-to-prod and merge-hotfix):
1. **The tag is checked:** a commit on `main`'s own line, a release or a hotfix, or the run stops before anything else.
2. **The owner approves it:** the run waits on the GitHub environment `prod`, whose only reviewer is the owner, and administrators cannot skip it. In the repository's **Actions** tab, open the run, then **Review deployments**. Nothing reaches the secret before.
3. **The bundle from the tag:** `bundle validate`, a `bundle plan` in the log, then `bundle deploy`, which stops rather than drop anything (`prevent_destroy`).
4. **`setup_warehouse`**, which fails while a load runs, before it changes anything: the new tables and models, and the web apps' grants.
5. **The web apps:** their new code on the app, `webapps-prod`, which shows the tag as its version.

A step that fails stops the ones after it, and nothing is rolled back. Once its cause is fixed outside the code, **Re-run failed jobs** starts again from the first step, as each can run twice. A fix in the code is a new release.

The sign-in is prod's service principal, `prod` (`aa8818db-1d3c-4c63-bf82-75712d79be23`, written in the workflow), with an OAuth secret: the environment `prod`'s secret `DATABRICKS_CLIENT_SECRET`. A secret lasts at most two years, one from 2027-03-15: before it ends, the owner generates a new one (Settings > Identity and access > Service principals > `prod` > Secrets) and replaces the environment's. Free Edition gives no way to sign in without a secret.

## 4. Check the connection (dev)

dbt's from the dev container, which is dev's (`DBT_CATALOG=dev`). It ends with `All checks passed!`:

```bash
dbt debug --connection
```

Prod has no dbt of its own to check with: its jobs sign in inside Databricks, and the first run of `setup_warehouse` (step 5) shows that they work.

## 5. Make the tables (the job `setup_warehouse`)

It creates every relation of the warehouse, empty: the tables Python writes (bronze's and `ctl_loads`), then the seeds, every dbt model and Elementary's tables. It also makes the web apps' two tables in their own database (Lakebase), and gives their app its rights on them and on `ref_rooms`: run it before the web apps' first use. In a catalog that has them already it keeps the loaded data. From this folder, after the deploy:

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
