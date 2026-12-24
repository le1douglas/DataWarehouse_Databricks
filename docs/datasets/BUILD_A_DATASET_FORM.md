# <Dataset in words>

<!--
The empty form of phase 1 (docs/datasets/ADDING_A_DATASET.md): copied to docs/datasets/<DATASET>.md, then this comment deleted.
- Claude fills in what the samples show, marked "from the sample", and asks the rest.
- The rest is answered with the person who knows the data. Each part says who answers it.
- The answers hold what is true now: a changed answer is rewritten in place, the old one goes to Decisions.
- Why each question is asked: the guide, 1.1.
-->

Dataset: `<dataset>`. Branch: `<branch>`.

## Status

| Phase | State | Date |
|---|---|---|
| 1. Design | not started | |
| 2. Bronze to silver | not started | |
| 3. Web app | not started, or not needed | |
| 4. Gold | not started | |
| 5. Readers | not started | |
| 6. Release | not started | |

State: not started, building, at the gate, done.

## The file

*The person who knows the data, and you.*

- **Samples** (in the scratchpad until they are test files, then in `dev`'s landing volume, `/Volumes/dev/dev_landing/<dataset>/`): the good one; the real bad ones, and what is wrong with each.
- **Who writes it**: a program of ours / a person / a program not ours.
- **Format**: a file: a csv with a header row, `,`, UTF-8, `"` as quote? If not, what. A draft: a table in the web apps' database, every column text.
- **How it arrives**: put in the landing volume by hand / a draft of a web app, whose Submit starts the load / read by a program that starts the load.
- **How often and how big**: deliveries per day or month, rows per delivery.

## The content

### Grain

*The person who knows the data; Claude fills the layers.*

One row is:

| layer | one row per | |
|---|---|---|
| csv, bronze | | |
| staging | | |
| silver | | |
| gold | | |

### Columns

*Claude fills the column, the example and the type from the sample; the person who knows the data the rest.*

| column, as the header spells it | what it means | unit | type | may be empty, and when | range or allowed values | example | gold: precision |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

Each range's ends, rounded to gold's precision, stay inside the range.

### Dates and times

- **The format as sent**, with its zone or offset:
- **Which day counts** (`local_date`, the day as the source wrote it):

### Empty and `n.a`

| what is sent | what it means | allowed in |
|---|---|---|
| empty | | |
| `n.a` | | |

### Business key

- **The columns that identify one real-world thing**, sent or derived:
- **When it arrives again**: the newest replaces the older one, with a warning? If not, what.

### Mapping

*What staging changes without a word. Anything not listed is refused, and fixed where it came from.*

| sent | becomes | why |
|---|---|---|
| | | |

### The rules

*Every rule, one row each: on the file (row count), on a column (required, format, range), across columns (in order, both or neither, required when), a link (reference data, another dataset), the business key. The person who knows the data gives the rule and the words of its message; Claude the data test and the bad value.*

| # | the rule, in words | data test | message, as the sender reads it | a bad value that breaks it |
|---|---|---|---|---|
| 1 | | | | |

## The web app

*Only for a dataset a web app writes. You, and the people who will use it.*

- **One screen shows**:
- **One Submit sends**:
- **What the app changes without a word** (such as `,` to `.`):
- **A keystroke it refuses**: what the cell does.
- **The row's status, `reading_status`** (every web app's, the first column of its own bronze table; each row `in_progress` until it is done):
  - its values besides `in_progress`, `measured` and `skipped`, and what makes a row each:
  - what each requires of the other columns (such as skipped: no values):
  - a row still `in_progress` at Submit: what the app makes it (such as skipped), or Submit waits until there is none:
- **What the app sets itself**, and how precise (such as `date_time`, to the second):
- **Which day a submission belongs to**, and what a second Submit of it replaces:

## The output

*You.*

### Readers

| who | how (Excel, Power BI, an app, OpenMetadata) | what they look at |
|---|---|---|
| | | |

### Gold

- **A dimension or a fact**, and its name:
- **Which rows reach it** (all, or such as rows with at least one value; a web app's every row, skipped included, with `reading_status`):
- **Its keys**: the primary key (the business key), `row_id` unique, foreign keys to:

### Existing gold models it changes

| model | what changes | what it shows when only one of its datasets has rows | read by (exposure) |
|---|---|---|---|
| | | | |

### Messages

- **Who fixes a refused file**, and the words they know:

## Names

*Claude drafts, you agree.*

- **The dataset**: `<dataset>` (bronze, staging, silver, gold, the job's `dataset` parameter, a web app's folder and url).
- **The columns sent, so bronze's, in order** (a csv's header, or a draft's columns, `record_index` last, kept in bronze only):
- **Terms for `docs/GLOSSARY.md`**:

  | term | means | not |
  |---|---|---|
  | | | |

## Decisions

*Newest last: the date, what was decided, who decided, the options rejected.*

- yyyy-mm-dd:

## Log

*Per session: what went unexpectedly, and what the guide could say. Emptied into the guide at each gate.*

### yyyy-mm-dd: phase <n>

- **Went unexpectedly**:
- **What the guide could say**:
