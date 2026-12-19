# GroSens readings

Dataset: `grosens_readings`, and its web app, `python/src/grosens_readings/`. Branch: `feature-1-2-0` (the user's choice, not a `feature-<name>`).

Built before the guide had phases: the web app came first, then bronze to silver, then gold and the daily sheet. The status below maps that onto the phases.

## Status

| Phase | State | Date |
|---|---|---|
| 1. Design | done | 2026-12-09 |
| 2. Bronze to silver | done | 2026-12-09 |
| 3. Web app | at the gate: one fix not yet seen in the page (below) | 2026-12-09 |
| 4. Gold | done | 2026-12-09 |
| 5. Readers | done: the Excel sheet reads the new columns, changed by the user | 2026-12-09 |
| 6. Release | building: docs done, nothing committed | 2026-12-09 |

Open:
- the web app's digits 0 to 9 only: `validate_cell_input` refuses `３` and `٤٥` when called, but the page still took `５` and `٦` after a restart of the `webapps` container, which seems not to run the repo's code. To check on Windows.
- commit, merge, release, and the first Submit on prod (phase 6).
- 2026-12-10: `reading_status`, and `date_time` set per row in the draft (Decisions). Built on dev: the DDL (journal entries' `reading_status` moved first too), staging (rules 11 to 13), silver, the test files (`reading_status` added, `test_12_reading_status.csv`), dev reset. Test loads as expected. The web app built (`grosens_readings_csv.py`: `update_value` sets `reading_status` and `date_time`, `skip_in_progress`, `copy_to`; the grid shows every column), tried by the user on dev: a cell cleared back to `in_progress`, a Submit refused on `ec_max`, then one published, 1 measured and 39 skipped. Gold built: `fct_grosens_readings` keeps the skipped rows, with `reading_status`, its keys there after `setup_warehouse`. The daily sheet checked: a skipped side null, as before; its columns unchanged, so its exposure too. To run: the full set of test loads.

## The file

- **Samples**: none from a source: the web app writes the file. The test files of 2026-12-09 were in the old user files folder (`test_*.csv`, never in git), described in the log; a new test file goes into `dev`'s landing volume, `/Volumes/dev/dev_landing/grosens_readings/`.
- **Who writes it**: a program of ours, the grosens_readings web app. A person reads the values off GroSens and types them in, the same kind of user as the drip and drain web app's. Anything off is an upstream fault, refused.
- **Format**: a csv with a header row, `,`, UTF-8, `"` as quote.
- **How it arrives**: Submit starts the load through Airflow's API, whose first task moves the draft to the landing volume as `grosens_readings/<yyyy-mm-dd>-grosens.csv`, overwriting the day's file.
- **How often and how big**: one file a day, sent again whole when changed; 40 rows. A day can have every room, some, or none; a day skipped has no file.

## The content

GroSens measures EC (mS/cm) and water content, WC (%), in the blocks. Each side of a flowering room has 3 sensors: `left` on benches 1, 2, 3, `right` on benches 5, 6, 7. What is recorded is the min and the max over the day of the average of the side's 3 sensors.

### Grain

One row is a flowering room side. Only `fct_journal_entries__daily` pivots the sides.

| layer | one row per | |
|---|---|---|
| csv, bronze | room side, per submission | append only: a day sent twice is there twice |
| staging | room side, of one load | `local_date` derived, values cast |
| silver | room side, local date | the day's latest submission |
| gold, `fct_grosens_readings` | room side, local date | every row, skipped included, rounded |
| `fct_journal_entries__daily` | room, day | the sides pivoted |

### Columns

| column, as the header spells it | what it means | unit | type | may be empty, and when | range or allowed values | example | gold: precision |
|---|---|---|---|---|---|---|---|
| `reading_status` | `measured`: a value of the row typed; `skipped`: none. Both set by Submit | | `text` | never | `measured`, `skipped` | `measured` | as is |
| `date_time` | when the row was submitted: set by Submit, the same moment on every row | | `timestamptz` | never | with its offset | `2026-12-09T14:05:12+01:00` | not in gold |
| `local_date` (derived) | the day of the readings, the start of `date_time`'s text | | `date` | never | | `2026-12-09` | as is |
| `room` | a flowering room | | `text` | never | a flowering room of `seed_rooms` | `1.30` | as is |
| `room_side` | half the room | | `text` | never | `left`, `right` | `left` | as is |
| `ec_min` | the day's min EC | mS/cm | `numeric` | yes, with `ec_max` | 0.01 to 99, at most `ec_max` | `2.4` | `numeric(4,2)` |
| `ec_max` | the day's max EC | mS/cm | `numeric` | yes, with `ec_min` | 0.01 to 99 | `3.15` | `numeric(4,2)` |
| `wc_min` | the day's min WC | % | `numeric` | yes, with `wc_max` | 0.01 to 99, at most `wc_max` | `48.5` | `numeric(4,2)` |
| `wc_max` | the day's max WC | % | `numeric` | yes, with `wc_min` | 0.01 to 99 | `61` | `numeric(4,2)` |

Any number of decimals typed. Silver keeps what the file sends (CLAUDE.md, Data rules); gold rounds to 2, half up (`48.125` to `48.13`): from 0.01 to 99, a value rounds to at least 0.01 and at most 99.00, so gold never shows `0.00`.

### Dates and times

- **The format as sent**: ISO, with its offset, to the microsecond as journal entries' (the shared `format_date_time`), set by the web app in the draft. Without an offset it is refused.
- **Which day counts**: the `local_date` of the row, the day it was submitted. Read at any time of the day, as min and max cover the whole day, and always on the day itself, never the next. Gold keeps the day only: `date_time` is when the values were typed in the web app, not when GroSens measured.

### Empty and `n.a`

| what is sent | what it means | allowed in |
|---|---|---|
| `n.a` | that value not read that day: written by Submit in every value left empty, as the draft is made ready (built 2026-12-10) | any value, EC and WC each both or neither; all four in a skipped row. A skipped row reaches silver, so it replaces that side's earlier row of the day |
| empty | in the draft, a value not typed yet: a cleared cell. Never sent once Submit writes `n.a`; until then, as `n.a` | as `n.a` |

Both are null from staging on (CLAUDE.md, Data rules). A cell never takes `n.a` typed: the web app takes digits only.

### Business key

- **The columns**: `local_date`, `room`, `room_side` (`local_date` derived).
- **When it arrives again**: the newest row replaces the whole row, even with fewer values (what it lost stays in bronze), with a warning. A day submitted again replaces every row of it: the load dialog says so, such as 18 rows replaced, which is what the user expects.

### Mapping

Staging maps nothing: it derives `local_date` and casts. The web app maps `,` to `.` (The web app, below).

### The rules

Together, rules 1, 2 and 4 mean every flowering room side once.

| # | the rule, in words | data test | message, as the sender reads it | a bad value that breaks it |
|---|---|---|---|---|
| 1 | 2 rows per flowering room of `ref_rooms`, one per side (40 today: 20 rooms × 2). Read from the seed, so a change of the flowering rooms needs nothing here | `dbt_expectations.expect_table_row_count_to_equal_other_table` against `ref_rooms` where `assigned_stage = 'flowering'`, `factor: 2` | the file must have 2 rows per flowering room (seed_rooms), one per room side | the header only; 39 rows |
| 2 | one row per local date, room and room side in the file | `unique_business_key_in_load_and_silver` | another GroSens reading in this file has the same local_date, room and room_side | one room side twice |
| 3 | a row already in silver is replaced, with a warning | `warn_overwritten_rows` | (its own) | the same day sent again: `published`, with warnings |
| 4 | the room a flowering room | `not_null_with_context`, `relationships_where_with_context` on `ref_rooms` with `assigned_stage = 'flowering'` | room is missing; room is not a flowering room in seed_rooms | `0.14`, a mother room |
| 5 | the room side `left` or `right` | `not_null_with_context`, `expression_is_true_with_context` | room_side is missing; room_side is not left or right | `middle` |
| 6 | `date_time` a date and time with an offset | `not_null_with_context` | date_time is missing, not a date and time, or has no timezone offset | `2026-12-09T14:05:12` |
| 7 | EC both or neither | `not_null_with_context` on each, `where` the other is there | ec_min is missing or not a number, while ec_max is there (type both or neither), and the same for ec_max | `ec_max` empty with `ec_min` there; `abc` |
| 8 | WC both or neither | the same, on WC | wc_min is missing or not a number, while wc_max is there (type both or neither), and the same for wc_max | `wc_min` empty with `wc_max` there |
| 9 | each value from 0.01 to 99 | `dbt_utils.accepted_range` on each | ec_min must be from 0.01 to 99, and the same for each | `0`, `0.004`, `100.5` |
| 10 | min at most max | `expect_column_pair_values_A_to_be_greater_than_B_with_context`, `or_equal` | ec_min cannot be bigger than ec_max; wc_min cannot be bigger than wc_max | `ec_min` above `ec_max` |
| 11 | `reading_status` `measured` or `skipped`, as journal entries' (without `unreliable`) | `not_null_with_context`, `expression_is_true_with_context` | reading_status is missing; reading_status is not measured or skipped | `in_progress` |
| 12 | a skipped row has no values, as journal entries' | `expression_is_true_with_context`, `where` skipped | the room side was skipped, so ec_min, ec_max, wc_min and wc_max must be empty | skipped, `ec_min` 2.4 |
| 13 | a measured row has EC or WC | `expression_is_true_with_context`, `where` measured | the room side was measured, so it needs EC or WC | measured, all four empty |

Known hole: a value that cannot be cast passes as null when its pair is null too (`.` in both, `３` in both), the reminder of `docs/REMINDERS.md`. The web app refuses both at the keystroke.

## The web app

Modelled on `journal_entries` (`python/src/journal_entries/`), simpler: no pen, no walk, no review page of its own.

- **One screen shows**: the day's draft, one line per room side, 40 lines.
- **One Submit sends**: the whole day, every row.
- **What the app changes without a word**: a `,` becomes `.` (a Dutch keyboard's number pad types `,`).
- **A keystroke it refuses**: the cell is put back as it was, by the server, so the text typed shows for a moment. A cell takes digits 0 to 9 and one separator, `,` or `.`, with at least one digit: a lone separator is refused, `2.` and `.5` are numbers.
- **What the app sets itself**, in the draft, values of the row like any other (the grid above: after a Submit; before the first, every row `in_progress`, `date_time` empty):
  - `reading_status`: `in_progress` when the day's draft is made, and until Submit, whatever is typed. Submit sets it on every row from its values: `measured` with a value, `skipped` without (empty or `n.a`). Set again at each Submit, so a row typed after one is `measured` at the next
  - `date_time`, to the microsecond: set by Submit, the same moment on every row. Empty until the first Submit
- **Which day a submission belongs to**: the day of the Submit, which names the file and stamps every row with the same moment. A second Submit of the day replaces the day, with no question: the grid shows what it replaces.
- **Past midnight** (2026-12-10): a file is always one day, as above. A draft typed before midnight and submitted after is the day of the Submit: the user's to check, as the values are.

### One page, `/grosens_readings`

- The status bar: Back to the home page at its left, `GroSens readings` and the day in its center, Submit at its right.
- A grid (AG Grid, as the review grid of journal entries): every column of the csv, in its order, the values as the csv holds them, the headers as the csv's names, the columns sharing the width. Only `ec_min`, `ec_max`, `wc_min` and `wc_max` editable; the others greyed out. The flowering rooms in the order of `seed_rooms.csv` (the morning rooms, then the afternoon ones), each `left` then `right`.

  ```
  reading_status  date_time                  room  room_side  ec_min  ec_max  wc_min  wc_max
  measured        2026-12-09T14:05:12.000000+01:00  1.30  left       2.4     3.15    48.5    61
  measured        2026-12-09T14:05:12.000000+01:00  1.30  right      2.5     3.2     n.a     n.a
  skipped         2026-12-09T14:05:12.000000+01:00  1.29  left       n.a     n.a     n.a     n.a
  skipped         2026-12-09T14:05:12.000000+01:00  1.29  right      n.a     n.a     n.a     n.a
  ```

- Each cell edited in place, written at once. Nothing checked: staging judges.
- The rooms: every flowering room of `ref_rooms`, in the order they are walked (its `record_index`), read from the warehouse through the DAG `get_reference_data` the first time a draft is made new in a server's process (`_shared/core/warehouse/rooms.py`). Staging's row count reads the same rooms, so nothing is kept by hand.

### The day's draft

- One file, `WORK_IN_PROGRESS_MOUNT/grosens_readings/grosens.csv`, as each walk's (`journal_entries/<walk>.csv`), the shared `WorkInProgressCsv` (`_shared/core/work_in_progress_csv.py`): it outlives a refresh and a restart. One tab at a time (`docs/CODING_STANDARDS.md`, One tab per draft).
- Submit's load moves it to the landing volume (Airflow copies it, then deletes it here). Made again when missing, by the page or an edit: copied back from today's file in the landing volume when there is one (`restore_draft`, a run waited for), its rows as Submit made them ready; else 2 rows per flowering room, `in_progress`, their values empty.
- A new day starts empty: the next day there is no file of the day, so new rows. Nothing compared.
- Never submitted, such as left past midnight: the draft is there, so kept, and its next Submit is that day's file. A file is always one day, as Submit gives every row its moment.
- Its format is the submitted file's: bronze's columns, `reading_status` and `date_time` set as above, then `record_index`, each row's place, which the grid does not show. A line of the grid is a row, its grid row id its `record_index`.
- After a load, published or refused: the grid shows the whole day, made again from the day's file, and what is typed since.

### Submit

- Takes the moment once, which names the file and is every row's `date_time`.
- Asks the landing volume, through Airflow (`find_landing_file`), whether the day's file is there: then the question first (Replace or Cancel).
- Makes the draft ready (`prepare_for_submit(moment)`): every row `measured` or `skipped` from its values, `date_time` the moment on every row, every value left empty `n.a`.
- Starts the load with `{dataset, draft, landing_file_name}`: its first task copies the draft as it is to `/Volumes/<catalog>/<catalog>_landing/grosens_readings/<yyyy-mm-dd>-grosens.csv`, overwriting the day's file, checks its size, then deletes the draft. The shared rule, `<yyyy-mm-dd>-<draft name>.csv` (`get_submitted_file_name`).
- What Submit does is the shared `SubmitFlow` (`_shared/ui/submit_flow.py`), the same for every web app. The load in the load dialog, "Sending the file" its first step, read from Airflow by the page every 2 seconds until it ends. A page that opens reads the latest load of today's file: running, it follows it; refused, its failures shown again. A Submit while a load of the file runs follows it, nothing started.
- Published: the dialog says so, with the rows replaced, and Done closes it.
- Refused: the load's failures of the file above the grid, its failures of rows on the grid's cells, each row found by its `record_index`. Fixed in place, then submitted again.

### Code

- `grosens_readings/core/`: the day's csv, `grosens_readings_csv.py` (`DATASET`, the keys, the rows), its row class, `grosens_reading.py`; its submission is the shared `Submission`. No UI, so tested without a browser.
- `grosens_readings/pages/home/`: the page, `home_page.py`, the shared submit page (`_shared/ui/submit_page.py`) with what a cell takes, `read_cell_input`: a number, its `,` made `.` (`core/decimal_input.py`).
- Shared with journal entries: in `_shared/core/warehouse/`, `submission.py`, `load_dataset.py` and `landing_files.py` (Airflow's calls), the file's name in `_shared/settings.py`, and in `_shared/ui/` the submit flow with its load dialog and report box, and the failure tooltip.
- The csv's columns are `GrosensReading`'s fields, in bronze's order, then `record_index` (`WorkInProgressCsv.get_file_columns`): a row class that drifts from bronze is refused by the load, at ingest.

## The output

### Readers

| who | how | what they look at |
|---|---|---|
| the growers | Excel, the daily sheet (exposure `excel_journal_entries_daily`) | `fct_journal_entries__daily`'s GroSens columns, per room per day |

### Gold

- **A fact**, `fct_grosens_readings`, of its own (Kimball), at the atomic grain: one row per room side and local date.
- **Which rows reach it**: every row, skipped included, with `reading_status`, as journal entries': a side skipped on purpose stays in gold. Filter on `reading_status`, as a skipped row has null values. Since 2026-12-10: until then rows with at least one value.
- **Its keys**: primary key `local_date, room, room_side`, `row_id` unique, foreign key `room` to `dim_rooms`.

### Existing gold models it changes

| model | what changes | what it shows when only one of its datasets has rows | read by (exposure) |
|---|---|---|---|
| `fct_journal_entries__daily` | its placeholders replaced by `<side>_grosens_ec_min`, `_ec_max`, `_wc_min`, `_wc_max`, `numeric(4,2)`, from `fct_grosens_readings`, pivoted on `room_side` | its spine starts at the first day of any dataset it shows and ends at the Sunday of the later of today and their last day: GroSens alone gives rows from its first day, the journal entries columns empty. A day skipped is still there, its GroSens columns null, as a day sent with 40 skipped rows | `excel_journal_entries_daily` |

### Messages

The person at the web app fixes a refused file, as for journal entries: the failures shown above the grid and on its cells.

## Names

- **The dataset**: `grosens_readings`, the dataset's and the web app's (folder, url `/grosens_readings`).
- **The csv header, so bronze's columns, in order**: `reading_status, date_time, room, room_side, ec_min, ec_max, wc_min, wc_max`, all `TEXT`. `reading_status` since 2026-12-10, not built yet.
- **Terms for `docs/GLOSSARY.md`**, in its section GroSens readings:

  | term | means | not |
  |---|---|---|
  | GroSens | the sensors in the blocks of the flowering rooms, 3 per room side | device, which takes journal entries |
  | GroSens reading | one room side's day: the min and max EC and WC | measurement; low and high |
  | Room side | half a flowering room: `left` benches 1 to 3, `right` 5 to 7 | side on its own (the relative position's); horizontal (a bench's) |
  | Water content | how much water a block holds, in %; WC in column names | moisture |

## Decisions

Newest last. By the user unless said otherwise.

- 2026-12-09:
  - the name `grosens_readings`, the dataset's and the web app's (the shell renamed from `python/src/grosens/`); EC in mS/cm, WC in %
  - written by the web app on the day itself, at any time; no batches
  - one grain, room side, from the csv to `fct_grosens_readings`; pivoted only in `fct_journal_entries__daily`
  - business key room, room side, local date; `left` is benches 1 to 3, `right` benches 5 to 7
  - one file per day, every flowering room side in it (40 rows), submitted again whole; the newest replaces. The 40 changes by hand with the flowering rooms
  - an empty row kept in silver, so it replaces; dropped in gold
  - EC and WC each a min and max pair, both or neither; min at most max
  - the csv header `min` and `max`, not the placeholders' `low` and `high`; `room_side`, not `side` or `horizontal`
  - gold: a fact of its own, `local_date` only, no `date_time`
  - the web app: one page, a grid of the day's draft, one line per room side, Submit; a `,` becomes `.` silently
  - rejected: one csv row per room, split into sides in staging (two silver rows would share one `row_id`); room and local date as silver's key (the uniqueness and overwrite tests expect one row per key); a draft per submission and empty rooms left out by the web app (an empty side would not replace its earlier row)
  - the web app first, the warehouse after; the shared UI moved to `_shared/` first. Kept on `feature-1-2-0`
  - the `webapps` service mounts the whole user files folder, not one bind per dataset
  - by Claude, confirmed: the grid's headers as the csv's names; a refused keystroke put back by the server
  - 2026-12-10: `date_time` to the microsecond, as journal entries', one shared `format_date_time` (`_shared/core/work_in_progress_csv.py`): the second was not needed, gold keeps only `local_date`. Before, to the second
  - 2026-12-10, not built yet: the draft is the web app's source of truth, every row from the start, a row's state in its values (`.scratch/webapps-shared-code/01_csv_base_class.md`). Submit copies the draft as it is. Past midnight settled below
  - 2026-12-10, not built yet: `reading_status`, as journal entries': `in_progress` when the draft is made, `measured` when a value is typed, back to `in_progress` when every value is cleared, `skipped` at Submit for every row still `in_progress`, which makes the draft ready. Staging accepts `measured` and `skipped` only; a skipped row has no values, a measured row EC or WC. The first column of its bronze table, so of the header, as in every web app's dataset (CLAUDE.md); not in `brnz_load_metadata_columns`, as a dataset no web app writes has none. The grid shows every column of the csv, in its order, the four values the only ones editable. Silver keeps it
  - 2026-12-10, not built yet: `date_time` a value of the row, set in the draft on each value typed and when Submit skips the row, no longer stamped at Submit on every row of the submitted file. Rejected: every row stamped when the draft is made, unneeded once untyped rows are skipped at Submit
  - 2026-12-10, not built yet, replaces the two above for when: `reading_status` and `date_time` set by Submit, as it makes the draft ready, not on each value typed. Every row `in_progress` until Submit; then `measured` with a value, `skipped` without, worked out again at each Submit; `date_time` the Submit's moment on every row, which gives a submitted draft its day (`start_over_if_earlier`). A draft never submitted carries over to the next day, and a Submit after midnight is the new day's: the user's to check. Rejected: the status and `date_time` on each value typed (a hook on every value set, `_complete_row`, for a status nothing reads before Submit); the draft's day from the file's last write time (not needed)
  - 2026-12-10: one draft file, `grosens_readings/draft.csv`, not one per day: kept after a publish, so the day is submitted again whole; removed as the page opens when a row of it is of an earlier day. Rejected: removed after a publish, as a walk's (an empty grid after a publish, and a second Submit the same day would replace the day's readings with 40 skipped rows, GroSens not asking before it overwrites)
  - 2026-12-10: gold keeps every row, skipped included, with `reading_status`, as journal entries': a side skipped on purpose stays in gold. Rejected: measured rows only, without `reading_status` (rows with at least one value, as before)
  - 2026-12-10: the daily sheet shows no GroSens `reading_status`: a skipped side is null there, as one never submitted. Rejected: `left_grosens_reading_status` and `right_grosens_reading_status`
  - by Claude, confirmed: the staging messages; both or neither as a conditional `not_null` on each value; min at most max as the pair test with `or_equal`; the switch to bronze's columns after silver; the test files and loads kept on dev
  - a lone separator: accepted as null in staging, refused by the web app
  - the range: WC above 0 and below 100, EC above 0 (WC `numeric(5,2)` in gold); then both below 99, both `numeric(4,2)`; then both from 0.01 to 99, inclusive, so gold never shows `0.00`
  - the daily sheet: three pivots, all `dbt_utils.pivot` (dbt_utils 1.4.1). GroSens on `room_side`, `agg` `any_value`, `quote_identifiers` false. Journal entries in two, drip and drain, then side, from a spine of the 4 combinations of side and drip or drain per room and day, its defaults (`reading_status` `missing`) set before the pivots. Rejected: a spine of `dim_absolute_positions` (14 positions per side and drip or drain would add a `missing` that `any_value` could pick over the reading); `unpivot` (nothing goes from columns to rows, and it reads its relation's columns as it compiles, one type for every value). Checked against the old sheet with `except all` both ways before the switch
  - the web app takes digits 0 to 9 only; the daily sheet's spine starts at the first day of any dataset it shows
  - `CLAUDE.md` unchanged: GroSens' rules are its own, in this doc

## Log

What the guide could say was folded into `docs/datasets/ADDING_A_DATASET.md` on 2026-12-09 (its Corrections). What stays here: what happened, and what is not the guide's (the environment).

### 2026-12-09: the web app, before the warehouse

The user's rule for the session: "unstopped until the web app is finished, except the writing to the real warehouse".

- **Went unexpectedly**:
  - the move of the shared UI split journal entries' `Submission` in two (`LoadDialog` imports it): bigger than planned.
  - with no bronze table, `DATASETS` stayed empty and the app kept its own column list, `CSV_COLUMNS`, switched to bronze's after silver. Submit could not be pressed on dev: it would start a load `ingest` refuses.
  - the `webapps` container mounted one folder per dataset: a Submit would have written inside the container.
  - AG Grid capitalizes the headers and overflowed the page at default widths: `headerName`, `flex: 1`.
  - Submit tested with NiceGUI's simulated user against a fake of Airflow's REST API, in the scratchpad, after three failed tries (`pytest-asyncio` not installed; `user_simulation` fails with a main file that calls `ui.run`).
- **The environment**, not folded (left for later, 2026-12-09):
  - Chrome reaches only the `webapps` container, `localhost:8080`: the dev container's ports are not forwarded (`localhost:8091` is Airflow's).
  - screenshots of the grid page stall ("renderer frozen"): the grid read through JavaScript instead. AG Grid draws only the rows in view, 24 of 40 in the DOM.
  - the dev container has no `pkill` or `ps`: a loop over `/proc` killed its own shell.
  - the `webapps` recreate command is written nowhere: `docker compose -f docker/compose.yaml -f docker/compose.dev.yaml up -d --no-deps webapps`, from the repo root, on Windows.
  - the dev container cannot check a bind of the `webapps` container: no Docker, no way in.

### 2026-12-09: the warehouse up to silver, then gold

The user's rule for the session: "continue with the implementation until silver is done, try to do it in one shot and report back at the end", no browser. Then gold and the daily sheet.

Test loads on dev, each a file written by a script into `user_files_dev/grosens_readings/`, one at a time:

| File | Result |
|---|---|
| `test_01_good.csv`, 40 rows, the last 2 rooms empty | `published`, 40 rows in silver, empty rows kept, decimals as sent (`3.105`) |
| `test_02_resubmit.csv`, the same day later, fewer values | `published`, 40 replaced, 40 `warn_overwritten_rows` warnings; the rows with fewer values kept fewer |
| `test_03_bad_values.csv`, one bad value per rule | `refused`, 11 tests on 12 rows, each on its own row and field |
| `test_04_header_only.csv` | `refused`, the row count |
| `test_05_39_rows.csv` | `refused`, the row count |
| `test_06_bad_header.csv`, `side` for `room_side` | `refused_at_ingest`, the header |
| `test_01_good.csv` again | `refused_at_ingest`, loaded before |
| `test_07_lone_dot.csv`, `.` in both values of a pair | `published`, the values null in silver, `.` in bronze |
| `test_09_below_99.csv`, under the earlier limit below 99 | `refused` on 99, 98.999 passed |
| `test_10_gold_new_day.csv` | `published`; in `fct_grosens_readings` 2 rows, rounded half up (`48.125` to `48.13`), the same in the daily sheet |
| `test_11_gold_resubmit.csv`, the same day | `published`, 40 replaced; an emptied side gone from the fact and null in the sheet; gold's keys there after both |

- **Went unexpectedly**:
  - a `: ` in a yml description broke the parse.
  - `accepted_range`'s `inclusive` is for both ends: WC's range open at one end only was two tests.
  - the staging models, the old ones too, fail sqlfluff's LT02 and ST06.
  - the daily sheet compared with the old one on dev before the switch: the journal entries columns equal, `except all` both ways, 120 rows.

### 2026-12-09: Submit in Chrome, then odd input

By Claude in Chrome, on dev, through the page only (the user's rule: no file written by hand). A good Submit first: `published`, the file in `user_files_dev/grosens_readings/2026-12-09.csv` through the `webapps` container's bind, its rows in `fct_grosens_readings`. Then `reset_database`, and odd input on the empty warehouse:

| Typed | What happened |
|---|---|
| `1e5`, `-1`, ` 5`, `1.2.3`, `<b>5</b>` | refused at the keystroke, the cell put back |
| a room or room side cell | not editable |
| Submit clicked twice | the second refused: "Not submitted: a submission is loading" |
| `٤٥` as `wc_min`, `60` as `wc_max` | let through by the web app; `refused`, the cell red |
| `３` and `４` as the EC pair | let through by the web app; `published` with both null, no warning |
| `0.001`, `0.004` | `published` under the earlier range, `0.00` in gold |
| `00045`, `98.9999` | `published`, `45.00` and `99.00` in gold |

- **Went unexpectedly**: Python's `\d` matches any script's digits; gold could show what staging refused (`0.00`, `99.00`); the daily sheet had no rows without journal entries. Each fixed the same day (Decisions), checked in Chrome but the digits (Status, Open).
