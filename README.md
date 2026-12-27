# Data Warehouse on Databricks

**A data warehouse with a medallion architecture (bronze, silver, gold), a Kimball star schema in gold and the write-audit-publish pattern: every submission of data is written to bronze, audited by data tests, and published to silver and gold only if it passes them all.**

It serves a commercial facility that grows plants in indoor rooms. Growers type their measurements into a web app, such as how much water the plants get and how much runs off, and read the results in Excel and Power BI.

It is based on real production code, not on a tutorial or a sample dataset: the rooms, the instruments, the rules and the mistakes people make while typing come from actual work.

Built with Databricks (Unity Catalog, Lakeflow Jobs, Lakebase, Apps), dbt, Python, NiceGUI, Docker, GitHub Actions, Excel and Power BI.

<!-- TODO, replace the box with: ![A web app next to the Power BI report](docs/images/web_app_and_report.png) -->

> 🖼️ **Image to come:** the web app a grower types in, next to the Power BI report it ends up in.

## A real-world process, not just a warehouse

The warehouse is one part of how people do their daily work: a grower measures, the app checks, the warehouse audits, and growers and managers decide on the result. These principles hold it together:

- **Understand the work first.** Every dataset starts with [a form](docs/datasets/ADDING_A_DATASET_FORM.md) the engineer and the domain expert fill in together.
- **Late is better than wrong.** One failed test refuses the whole submission, and the reports keep the last good version.
- **Help people get it right.** The [web app](python/src) runs the warehouse's own tests and shows each problem on its cell, before anything is sent.
- **Make the safe way the only way.** [CI](.github/workflows/ci.yml) checks every pull request into `main`, and only GitHub [deploys to production](.github/workflows/deploy.yml), after a manual approval.
- **Give only the access needed.** Dev and prod have separate identities, and the reports read only gold.
- **Write it down.** The [datasets](docs/datasets), the [vocabulary](docs/GLOSSARY.md) and the [standards](docs/CODING_STANDARDS.md) are documented next to the code, and change with it.

## Architecture overview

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

## Warehouse

### Layers

| Layer | What it holds |
|---|---|
| **Bronze** | every submission exactly as it arrived, including the refused ones |
| **Silver** | only the rows that passed every test, one per real-world thing |
| **Gold** | the Kimball star schema the reports read |

Next to the layers, a **control** schema keeps the state of every load (landed, accepted, refused, published or failed) and the compiled data tests the web apps check a draft with.

Each submission goes through one job, `load_dataset`, in four steps:

1. **Ingest** refuses a file it cannot read or has seen before, and copies the rest into bronze.
2. **Audit** gives the values their types and runs the data tests, on this submission alone.
3. **Publish** updates silver and gold, only if every test passed.
4. **Record outcome** writes down in control how the load ended.

### The star schema in gold

Gold follows Kimball: facts (`fct_`) hold the readings, one row per measurement per day, and dimensions (`dim_`) describe where, with what and on which plants. Main columns only:

```mermaid
erDiagram
    dim_devices |o--o{ fct_journal_entries : "device"
    dim_absolute_positions ||--o{ fct_journal_entries : "absolute_position"
    dim_plants_batches |o--o{ fct_journal_entries : "pp_number"
    dim_rooms ||--o{ fct_grosens_readings : "room"

    fct_journal_entries {
        date local_date PK
        string absolute_position PK, FK
        string device FK
        string pp_number FK
        string reading_status
        int ml
        decimal ec
        decimal ph
        decimal temperature
    }
    fct_grosens_readings {
        date local_date PK
        string room PK, FK
        string room_side PK
        string reading_status
        decimal ec_min
        decimal ec_max
        decimal wc_min
        decimal wc_max
    }
    dim_absolute_positions {
        string absolute_position PK
        string room
        int bench
        string depth
        string horizontal
        string vertical
    }
    dim_rooms {
        string room PK
        string room_time
        int floor_number
        string assigned_stage
        int benches_total
    }
    dim_plants_batches {
        string pp_number PK
        string room
        string strain
        date date_flower_start
        date date_flower_end
        int plants_number
    }
    dim_devices {
        string device PK
        string manufacturer
    }
```

Not in the diagram: `fct_journal_entries__daily`, a wide helper table made from the star schema for the daily sheet in Excel.

### Lineage

How each dataset travels through the dbt models, from bronze to gold:

```mermaid
flowchart TB
    subgraph bronze [Seeds and bronze]
        seeds
        brnz_plants_batches
        brnz_journal_entries
        brnz_grosens_readings
    end

    subgraph silver [Staging and silver]
        ref["ref_ views<br>rooms, positions, devices"]
        slvr_plants_batches["stg_plants_batches<br>slvr_plants_batches"]
        slvr_journal_entries["stg_journal_entries<br>slvr_journal_entries"]
        slvr_grosens_readings["stg_grosens_readings<br>slvr_grosens_readings"]
    end

    subgraph gold [Gold]
        dims["dim_rooms<br>dim_devices<br>dim_absolute_positions<br>dim_relative_positions"]
        dim_plants_batches
        fct_journal_entries
        fct_grosens_readings
        fct_journal_entries__daily
    end

    seeds --> ref --> dims
    brnz_plants_batches --> slvr_plants_batches --> dim_plants_batches
    brnz_journal_entries --> slvr_journal_entries --> fct_journal_entries
    brnz_grosens_readings --> slvr_grosens_readings --> fct_grosens_readings
    dims --> dim_plants_batches
    dims --> fct_journal_entries
    dim_plants_batches --> fct_journal_entries
    fct_journal_entries --> fct_journal_entries__daily
    fct_grosens_readings --> fct_journal_entries__daily
```

Left out to keep it readable: `fct_journal_entries__daily` also reads the dimensions directly.

## Web apps

Growers enter their readings in two [web apps](python/src): one for the journal entries, measured with a Bluetooth pen, and one for the GroSens readings. Both work on a draft, which enters the warehouse only once it is submitted.

### Checked twice: in the app, then in the pipeline

The same dbt data tests run at two moments. The first is quick feedback for the grower, the second is the gate that protects the warehouse.

```mermaid
flowchart LR
    subgraph app ["1. In the web app"]
        draft[Draft] -->|Submit| check{Check}
        check -->|a test fails:<br>shown on its cell| draft
    end

    subgraph pipeline ["2. In the pipeline"]
        bronze[(Bronze)] --> audit{Audit}
        audit -->|every test passes| silver[(Silver and gold)]
        audit -->|a test fails| refused[Refused whole]
    end

    check -->|every test passes| bronze
    rules[/dbt data tests/] -.-> check
    rules -.-> audit
```

<!-- TODO, replace the box with: ![A wrong value corrected before it is sent](docs/images/check_at_submit.gif) -->

> 🎬 **GIF to come:** a wrong value typed in the web app, Submit, its cell marked with the reason, then corrected and submitted.

## Project structure

| Folder | What it is for |
|---|---|
| [`analytics/`](analytics) | The Excel and Power BI reports. |
| [`data_build_tool/`](data_build_tool) | The dbt project: the models of each layer, the data tests. |
| [`databricks/`](databricks) | Everything deployed to Databricks: the jobs with their code, the storage, the database and the web apps' hosting. |
| [`docker/`](docker) | The images for development and CI, with every dependency locked, and the .env file. |
| [`docs/`](docs) | The standards, the glossary, the guide to add a dataset, and the filled-in form of each one. |
| [`python/`](python) | The web apps growers enter their readings in. |
| [`.devcontainer/`](.devcontainer) | The development environment, opened ready to use in VS Code. |
| [`.githooks/`](.githooks) | The checks before each commit: no secrets, no direct commits to `main` or `dev`. |
| [`.github/`](.github) | CI, and the deployment to production. |
| [`.claude/`](.claude) | The AI assistant's settings and skills. |

To set it up in a workspace of your own, follow [databricks/README.md](databricks/README.md).

## Working with AI

This repo is written to be worked on with Claude Code. What the assistant needs to know is written down, which helps a new colleague just as much.

- **Rules and traps:** [CLAUDE.md](CLAUDE.md) holds what the code cannot show.
- **Shared words and style:** the [glossary](docs/GLOSSARY.md), the [coding standards](docs/CODING_STANDARDS.md) and the [git standards](docs/GIT_STANDARDS.md).
- **Guided work:** [skills](.claude/skills) for each git action, and a [dataset guide](docs/datasets/ADDING_A_DATASET.md) where the AI stops at each gate for a person to judge.
- **Checking instead of guessing:** an [MCP server](.mcp.json) lets it query the dev warehouse.
- **Limits:** it has no rights on production, and its code goes through the same CI as anyone's.
