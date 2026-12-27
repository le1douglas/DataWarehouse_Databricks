<!-- STUB: each "TODO" says what the section will hold. The bullets are raw material, to rewrite. -->

# Data Warehouse on Databricks

> TODO: one sentence on what it is, then badges (CI, release, licence).

A data warehouse for measurements taken in growing rooms, built so that bad data never reaches the people reading it.

> TODO: hero image, the web app next to a report.

## The problem

> TODO: 3 or 4 sentences. Who measures what, who reads it, what went wrong before.

## What it does

> TODO: a GIF of the path from reading to report: a reading typed, a bad value refused on its cell, the load, the daily sheet.

- Growers enter readings in a web app, by hand or straight from a Bluetooth pen.
- The warehouse checks them against its own rules before anything is sent.
- Each delivery is loaded whole or refused whole.
- Reports in Excel and Power BI read only what passed.

## Architecture

> TODO: the C4 landscape view, exported from `docs/diagrams/workspace.dsl`, and one sentence per layer.

| Layer | What it holds |
|---|---|
| Bronze | every delivery as it arrived, all text, append-only, refused ones too |
| Staging | one delivery, typed and tested |
| Silver | the rows that passed, one per business key |
| Gold | the star schema the reports read |

## How a load works

> TODO: a screenshot of a refused and an accepted run of `load_dataset`.

1. **`ingest`** (Python, Spark) refuses content loaded before, or columns that do not match, then copies the rows into bronze.
2. **`audit`** (dbt) builds staging for this load only, and runs its data tests.
3. **`publish`** (dbt) merges it into silver and rebuilds gold, only if every test passed.
4. **`record_outcome`** (SQL) writes how the load ended.

## One set of rules, two judges

> TODO: the part most worth explaining. A screenshot of a failed check, on its cell.

The rules are dbt tests, written once, in the warehouse. The web apps hold none of their own: at Submit they run the same compiled tests on the draft, before anything is sent. The check advises the user, the load decides.

```mermaid
sequenceDiagram
    actor User
    participant App as Web app
    participant Rules as Warehouse rules
    participant Load as Load
    User->>App: Submit
    App->>Rules: judge the draft
    alt a test fails
        Rules-->>App: which rows, which cells, why
        App-->>User: corrected on the spot, nothing sent
    else every test passes
        App->>Load: start
        App-->>User: submitted, no waiting
        Load->>Rules: judge the delivery again
        Load-->>Load: publish
    end
```

- Before, a user learned of a mistake from the load, about two minutes after Submit. The check takes seconds.
- A load refused after its check passed is a bug or a race, for the engineer, not something the user must fix.

## Data model

> TODO: gold's ERD from Catalog Explorer, and the grain of each fact.

## Key decisions

> TODO: one short paragraph each: the choice, the alternative, the cost.

- **Refuse the whole delivery**, not set bad rows aside: silver is late rather than silently incomplete. Bronze keeps what was refused.
- **From Postgres to Databricks.** TODO: why, in the owner's words.
- **Lakeflow Jobs in place of a local Airflow:** nothing here needs a scheduler of its own, and the pipeline no longer depends on a local machine.
- **Drafts in Lakebase, not files:** a save writes one row, in milliseconds, and the load reads the table through Unity Catalog, with no csv in between.
- **No transaction across bronze and the load's state:** bronze is written first, then `landed`, so a recorded load always has its rows.
- **Keys declared, not enforced:** Databricks enforces none, so tests keep them true, and the keys are there for Power BI and the ERD.
- **Two catalogs in one workspace** for dev and prod: Free Edition allows one workspace.

## Engineering practices

> TODO: a screenshot of a CI run and of the deploy waiting for approval.

- CI on each pull request into `main`: linters, type checker, unit tests, a secret scan, then a real deploy to dev.
- Prod is deployed by GitHub from a release's tag, after an approval.
- Infrastructure as code: jobs, schemas, volumes, app and database are one Databricks bundle.
- A service principal per environment. The reports' own can read gold and nothing else.

## Stack

> TODO: a table, tool and what it does here.

Databricks (Unity Catalog, Lakeflow Jobs, SQL warehouse, Lakebase, Apps), dbt v2, Python, NiceGUI, Docker, GitHub Actions, Excel, Power BI.

## Repository map

| Folder | What it holds |
|---|---|
| `databricks/` | the bundle: its jobs, their code and tests, and the setup of a workspace |
| `data_build_tool/` | the dbt project: models, tests, macros, seeds |
| `python/` | the web apps and their tests |
| `analytics/` | the Excel and Power BI reports |
| `docker/`, `.devcontainer/` | the development environment |
| `docs/` | the standards, the glossary, the diagrams |

## Run it yourself

> TODO: what is needed (a Databricks Free Edition workspace, Docker, VS Code), the shortest path to a first load, and sample files, one good and one bad.

The full setup is in [databricks/README.md](databricks/README.md).

## Known limitations

> TODO: keep to what a reader would ask about.

- Free Edition stops the web app 24 hours after each start, so there is no permanent demo.
- A delivery is judged whole: one bad row holds back the others.
- No job yet replays a load from bronze.
- What is parked is in [docs/REMINDERS.md](docs/REMINDERS.md).

## Documentation

- [Glossary](docs/GLOSSARY.md): the domain's words.
- [Coding standards](docs/CODING_STANDARDS.md) and [git standards](docs/GIT_STANDARDS.md).
- [Adding a dataset](docs/datasets/ADDING_A_DATASET.md): the engineer's guide, up to the first load in prod, and [the form](docs/datasets/ADDING_A_DATASET_FORM.md) the domain expert and the engineer fill in together.

## Licence

> TODO: choose one.
