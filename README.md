
# DataWarehouse

Data warehouse, medallion architecture (raw bronze, cleaned silver, business ready gold), on Databricks Free Edition.

The design goal is that bad data never reaches silver: a file that fails its data tests is refused, and it is fixed where it came from. Bronze is append-only, so a refused load stays there as a record of what arrived. Gold is where the data modeling happens.

## How it runs
- **The warehouse:** two catalogs in one Databricks workspace, `dev` and `prod`, each with its bronze, silver, gold and control schemas and a landing volume per dataset.
- **The loads:** one delivery of one dataset, a file in its landing volume or a web app's draft, is one run of the Lakeflow job `load_dataset`: Python copies it into bronze, then dbt v2 audits it in staging and publishes it to silver and gold. A load that fails its data tests is refused, and the reasons are in the `control` schema.
- **The web apps:** NiceGUI pages a grower enters a walk or a sheet in, a Databricks App per environment, their drafts in Lakebase. Submit starts the draft's load, which reads its rows from Lakebase.
- **The readers:** Excel through the Databricks ODBC driver, and Power BI Desktop, read gold.
- **Dev and prod:** dev is deployed from the dev container (`.devcontainer/dev`), any branch. Prod is deployed by GitHub from a release's tag, once the owner approves (`.github/workflows/deploy.yml`).

## Where to read on
- `databricks/README.md`: the bundle, its jobs and app, how each environment is deployed and granted.
- `docs/DATABRICKS_DECISIONS.md`: why it is built this way. `docs/DATABRICKS_ROADMAP.md`: the migration from Postgres, and what is left.
- `docs/datasets/ADDING_A_DATASET.md`: adding a dataset, from a first sample file to its first load in prod.
- `docs/CODING_STANDARDS.md`, `docs/NICEGUI_STANDARDS.md`, `docs/GIT_STANDARDS.md`, `docs/GLOSSARY.md`: the standards and the domain's names.
- `docs/REMINDERS.md`: unfinished business, parked on purpose.
