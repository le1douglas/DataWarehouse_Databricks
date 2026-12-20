# Setting up an environment in Databricks

How a catalog, `dev` or `prod`, is made ready for the pipeline: once per environment, and again only in a new workspace. Why it is done this way is in `docs/DATABRICKS_DECISIONS.md`.

| Step | Who | Where |
|---|---|---|
| 1. Create the catalog | the owner | the workspace's UI |
| 2. Grant the catalog | the owner | the workspace's SQL editor |
| 3. Deploy the bundle | anyone in the dev container | `databricks bundle deploy` |
| 4. Check the connection (dev) | the dev container | `dbt debug` |
| 5. Make the tables | anyone in the dev container | the job `setup_warehouse` |
| 6. Start the web apps | anyone in the dev container | `databricks bundle run webapps` |

## 1. Create the catalog (the UI)

The bundle cannot do this: on Free Edition's default storage, only the UI or SQL can create a catalog.

1. In the left sidebar, click **Catalog**.
2. Click **Create catalog**, or **+** and then **Create a catalog**.
3. **Catalog name:** `dev` (or `prod`), lowercase.
4. Type: **Standard**. Storage: **Use default storage**, with no location.
5. Click **Create**. Skip the optional next steps: the grants are step 2.

## 2. Grant the catalog (the SQL editor)

Two identities on each catalog, by name:
- **The owner, all privileges on `dev`:** uploading files to the landing volumes and querying every layer. On `prod` the owner's grants are narrower, settled with prod's release (`docs/DATABRICKS_ROADMAP.md`, Phase 9, step 6).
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

Prod's is refused from the dev container: only prod's own service principal may deploy it (`run_as` in `databricks.yml`), from GitHub, with `.github/workflows/deploy.yml`, started by the release's tag and approved by the owner. The same by hand, for reference, from the release's tag, as the web apps' image is: the tag's `databricks`, `data_build_tool` and `python` folders, exported with `git archive` into a folder of its own, never the working copy. Deploy it before `03_setup_prod.cmd` whenever the release changed `databricks.yml`, `resources/`, `src/` or the dbt project, and on the first release: the web apps start its job. The deployment's state is kept in the workspace, not in the folder, so a new folder each time is fine.

```bash
cd /usr/app
git fetch --tags
V=vX.Y.Z                           # the release, RELEASE in docker/.env.prod
rm -rf /tmp/bundle-$V && mkdir /tmp/bundle-$V
git archive "$V" databricks data_build_tool python | tar -x -C /tmp/bundle-$V
cd /tmp/bundle-$V/databricks
databricks bundle plan -t prod --var release=$V     # read it: what the deploy will add, change or delete
databricks bundle deploy -t prod --var release=$V   # release: the version the web apps show
databricks bundle plan -t prod --var release=$V     # after a deploy: nothing to add, change or delete
```

Prod's schemas and volumes have `prevent_destroy`: a deploy that would drop one, such as a volume removed from `databricks.yml`, fails instead.

A new dataset adds its volume to `databricks.yml`, then a deploy.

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
