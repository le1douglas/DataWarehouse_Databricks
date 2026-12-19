# Setting up an environment in Databricks

How a catalog, `dev` or `prod`, is made ready for the pipeline: once per environment, and again only in a new workspace. Why it is done this way is in `docs/DATABRICKS_DECISIONS.md`.

| Step | Who | Where |
|---|---|---|
| 1. Create the catalog | the owner | the workspace's UI |
| 2. Grant the catalog | the owner | the workspace's SQL editor |
| 3. Deploy the bundle | anyone in the dev container | `databricks bundle deploy` |
| 4. Check the connections | the dev container, then Windows | `dbt debug` |
| 5. Make the tables | anyone in the dev container | the job `setup_warehouse` |

## 1. Create the catalog (the UI)

The bundle cannot do this: on Free Edition's default storage, only the UI or SQL can create a catalog.

1. In the left sidebar, click **Catalog**.
2. Click **Create catalog**, or **+** and then **Create a catalog**.
3. **Catalog name:** `dev` (or `prod`), lowercase.
4. Type: **Standard**. Storage: **Use default storage**, with no location.
5. Click **Create**. Skip the optional next steps: the grants are step 2.

## 2. Grant the catalog (the SQL editor)

Two grants on each catalog:
- **`account users`, all privileges:** the owner's access, uploading files to the landing volumes included. It also covers anyone added to the account later, which is accepted.
- **The environment's service principal, all privileges:** the pipeline's own grant, so it keeps working if the first is ever narrowed. Each environment has its own: `dev`'s is the service principal named `dev`; `prod`'s is made in Phase 9 (`docs/DATABRICKS_ROADMAP.md`). The UI's grant dialog does not offer a service principal by name: in SQL it is named by its application ID, `DATABRICKS_CLIENT_ID` in the environment's env file, in backticks.

In the left sidebar, click **SQL Editor**, open a new tab, pick the SQL warehouse, paste the statements for the catalog, select all of them and click **Run selected** (Ctrl+Shift+Enter):

```sql
-- dev: the service principal dev
GRANT ALL PRIVILEGES ON CATALOG dev TO `account users`;
GRANT ALL PRIVILEGES ON CATALOG dev TO `fd6e9cac-141a-43f7-bf1f-8fca7bd0e81b`;
GRANT MANAGE ON CATALOG dev TO `fd6e9cac-141a-43f7-bf1f-8fca7bd0e81b`;

-- prod: its own service principal's application ID, once it is made (Phase 9)
GRANT ALL PRIVILEGES ON CATALOG prod TO `account users`;
GRANT ALL PRIVILEGES ON CATALOG prod TO `<prod's application ID>`;
```

`MANAGE` is only for a service principal that takes over from another, as `dev` did: replacing or dropping a view needs its owner or `MANAGE`, which `ALL PRIVILEGES` does not include. In a new catalog the service principal owns everything it creates, and does not need it.

A grant that already exists changes nothing, so running them again is harmless. To check: **Catalog**, the catalog, the **Permissions** tab, which lists both with ALL PRIVILEGES, and `MANAGE` where it was granted.

## 3. Deploy the bundle (the dev container)

It creates the schemas (`bronze`, `silver`, `gold`, `seeds`, `control`, `elementary`, `landing`, each with the environment's prefix) and one landing volume per dataset, owned by the service principal, and the jobs (`resources/`, their code in `src/`, and the dbt project, uploaded with them). Never while a load runs: its next tasks would run the new code.

The prefix is each target's `name_prefix` in `databricks.yml`, `[dev] ` or `[prod] `: a schema is `dev_bronze` or `prod_bronze`, a job `[dev] <name>` or `[prod] <name>`, and the volumes keep their names, in `dev_landing` or `prod_landing`. Dev is also in development mode (`mode: development`), so only the service principal `dev` can deploy it: the mode wants the deployer's name in the prefix.

From this folder:

Dev's from the working copy, whatever the branch:

```bash
cd /usr/app/databricks
databricks bundle deploy -t dev
databricks bundle plan -t dev      # after a deploy: nothing to add, change or delete
```

Prod's from the release's tag, as prod's images are: the tag's `databricks` and `data_build_tool` folders, exported with `git archive` into a folder of its own, never the working copy. Deploy it before `03_setup_prod.cmd` whenever the release changed `databricks.yml`, and on the first release: `setup_warehouse` needs the schemas. The deployment's state is kept in the workspace, not in the folder, so a new folder each time is fine.

```bash
cd /usr/app
git fetch --tags
V=vX.Y.Z                           # the release, RELEASE in docker/.env.prod
rm -rf /tmp/bundle-$V && mkdir /tmp/bundle-$V
git archive "$V" databricks data_build_tool | tar -x -C /tmp/bundle-$V
cd /tmp/bundle-$V/databricks
databricks bundle plan -t prod     # read it: what the deploy will add, change or delete
databricks bundle deploy -t prod
databricks bundle plan -t prod     # after a deploy: nothing to add, change or delete
```

Prod's schemas and volumes have `prevent_destroy`: a deploy that would drop one, such as a volume removed from `databricks.yml`, fails instead.

A new dataset adds its volume to `databricks.yml`, then a deploy.

## 4. Check the connections

From the dev container, which is dev's (`DBT_CATALOG=dev`):

```bash
dbt debug --connection
```

From Windows, in PowerShell at the repo root, with the environment's stack up (`exec` runs in the running container, so it recreates nothing):

```
# dev
docker compose -f docker/compose.yaml -f docker/compose.dev.yaml exec airflow-scheduler dbt debug --connection

# prod: its own stack, reading docker/.env.prod (DBT_CATALOG=prod)
docker compose -f docker/compose.yaml -f docker/compose.prod.yaml --env-file docker/.env.prod exec airflow-scheduler dbt debug --connection
```

Both end with `All checks passed!`.

## 5. Make the tables (the job `setup_warehouse`)

It creates every relation of the warehouse, empty: the tables Python writes (bronze's and `ctl_loads`), then the seeds, every dbt model and Elementary's tables. In a catalog that has them already it keeps the loaded data. From this folder, after the deploy:

```bash
databricks bundle run -t dev setup_warehouse
```

Run it again after a seed or a model changes: deploy first, as the job runs the deployed copy of the dbt project.

Dev only, the job `reset_database` drops every table and view of the `dev_` schemas, then does what `setup_warehouse` does. All loaded data is lost, bronze and `ctl_loads` too; the schemas and the landing volumes stay, with their files:

```bash
databricks bundle run -t dev reset_database
```

Both fail at once while a run of `load_dataset` is queued or running. They do not see a load started after that check, nor each other: run one at a time, and start no load meanwhile.
