# Data Warehouse on Databricks

**A data warehouse with a medallion architecture (bronze, silver, gold), a Kimball star schema in gold and the write-audit-publish pattern: every delivery of data is written to bronze, audited by data tests, and published to silver and gold only if it passes them all.**

It serves a commercial facility that grows plants in indoor rooms. Growers type their measurements into a web app, such as how much water the plants get and how much runs off, and read the results in Excel and Power BI.

It is based on real production code, not on a tutorial or a sample dataset: the rooms, the instruments, the rules and the mistakes people make while typing come from actual work.

Built with Databricks (Unity Catalog, Lakeflow Jobs, Lakebase, Apps), dbt, Python, NiceGUI, Docker, GitHub Actions, Excel and Power BI.

## A real-world process, not just a warehouse

The warehouse is one part of how people do their daily work: a grower measures, the app checks, the warehouse audits, and growers and managers decide on the result. These principles hold it together:

- **Understand the work first.** Every dataset starts with [a form](docs/datasets/ADDING_A_DATASET_FORM.md) the engineer and the domain expert fill in together.
- **Late is better than wrong.** One failed test refuses the whole delivery, and the reports keep the last good version.
- **Help people get it right.** The [web app](python/src) runs the warehouse's own tests and shows each problem on its cell, before anything is sent.
- **Make the safe way the only way.** [CI](.github/workflows/ci.yml) checks every pull request into `main`, and only GitHub [deploys to production](.github/workflows/deploy.yml), after a manual approval.
- **Give only the access needed.** Dev and prod have separate identities, and the reports read only gold.
- **Write it down.** The [datasets](docs/datasets), the [vocabulary](docs/GLOSSARY.md), the [standards](docs/CODING_STANDARDS.md) and the [architecture](docs/diagrams/workspace.dsl) are documented next to the code, and change with it.

## Architecture

<!-- the C4 landscape view, exported from docs/diagrams/workspace.dsl, replaces this drawing -->

```mermaid
flowchart LR
    grower([Grower]) --> app[Web apps]
    pen[Bluetooth pen] --> app
    engineer([Engineer]) --> files[Files]

    subgraph databricks [Data warehouse on Databricks]
        bronze[(Bronze)] --> tests{Data tests}
        tests -->|every test passes| silver[(Silver)]
        silver --> gold[(Gold)]
        tests -->|one test fails| refused[Refused whole]
    end

    app --> bronze
    files --> bronze
    gold --> reports[Excel and Power BI]
    reports --> manager([Growers and managers])
```

| Layer | What it holds |
|---|---|
| **Bronze** | every data submission exactly as it arrived, including the refused ones |
| **Silver** | only the rows that passed every test, one per real-world thing |
| **Gold** | the kimball star schema the reports read |

Each delivery goes through one job, `load_dataset`, in four steps:

1. **Ingest** refuses a file it cannot read or has seen before, and copies the rest into bronze.
2. **Audit** gives the values their types and runs the data tests, on this delivery alone.
3. **Publish** updates silver and gold, only if every test passed.
4. **Record outcome** writes down how the load ended.

The full model of the system is kept as code, in the C4 notation: [workspace.dsl](docs/diagrams/workspace.dsl).

## Project structure

| Folder | What it is for |
|---|---|
| [`analytics/`](analytics) | The Excel and Power BI reports, the end of the line and the reason for the rest. |
| [`data_build_tool/`](data_build_tool) | The dbt project: the models of each layer, the data tests and the reference data. |
| [`databricks/`](databricks) | Everything deployed to Databricks: the jobs with their code and tests, the storage, the database and the web apps' hosting. |
| [`docker/`](docker) | The images for development and CI, with every dependency locked, so both run the same versions. |
| [`docs/`](docs) | The standards, the glossary, the architecture diagrams, the guide to add a dataset, and the filled-in form of each one. |
| [`python/`](python) | The web apps growers enter their readings in, and their tests. |
| [`.claude/`](.claude) | The AI assistant's settings and skills. |
| [`.devcontainer/`](.devcontainer) | The development environment, opened ready to use in VS Code. |
| [`.githooks/`](.githooks) | The checks before each commit: no secrets, no direct commits to `main` or `dev`. |
| [`.github/`](.github) | CI, and the deployment to production. |

To set it up in a workspace of your own, follow [databricks/README.md](databricks/README.md).

## Working with AI

This repo is written to be worked on with Claude Code. What the assistant needs to know is written down, which helps a new colleague just as much.

- **Rules and traps:** [CLAUDE.md](CLAUDE.md) holds what the code cannot show.
- **Shared words and style:** the [glossary](docs/GLOSSARY.md), the [coding standards](docs/CODING_STANDARDS.md) and the [git standards](docs/GIT_STANDARDS.md).
- **Guided work:** [skills](.claude/skills) for each git action, and a [dataset guide](docs/datasets/ADDING_A_DATASET.md) where the AI stops at each gate for a person to judge.
- **Checking instead of guessing:** [MCP servers](.mcp.json) let it query the dev warehouse and validate the architecture diagram.
- **Limits:** it has no rights on production, and its code goes through the same CI as anyone's.
