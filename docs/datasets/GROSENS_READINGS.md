# GroSens readings

The filled form (`docs/datasets/ADDING_A_DATASET_FORM.md`), with the engineer's part below it. Moved to this format on 2026-12-27 from the dataset's earlier doc and the code: the domain expert has not read it back yet, and what nobody has answered is under [Open questions](#12-open-questions).

| | |
|---|---|
| Domain expert | |
| Engineer | |
| Who to ask when the domain expert is away | |
| Last changed | 2026-12-27 |

## 1. The work today

- **What is this data about, and why is it collected?** The EC and the water content in the blocks of the flowering rooms, measured by the GroSens sensors. Shown next to the drip and drain readings of the same room and day.
- **How is it collected, step by step?** The sensors measure by themselves. Each side of a flowering room has 3: `left` on benches 1, 2 and 3, `right` on benches 5, 6 and 7. Once a day, at any time, a person reads the day's lowest and highest values off GroSens and types them into the web app.
- **Where is it written down now?** In the grosens_readings web app.
- **What happens to it afterwards?** The growers see it in their daily sheet in Excel, and it is in the Power BI report.
- **What goes wrong, or takes too long, today?** Open question 1.
- **What should stay exactly as it is?** Open question 1.

## 2. Examples

- **A good example**, complete and correct, as the web app sends it:

  ```
  reading_status  date_time                         room  room_side  ec_min  ec_max  wc_min  wc_max
  measured        2026-12-09T14:05:12.000000+01:00  1.30  left       2.4     3.15    48.5    61
  measured        2026-12-09T14:05:12.000000+01:00  1.30  right      2.5     3.2     n.a     n.a
  skipped         2026-12-09T14:05:12.000000+01:00  1.29  left       n.a     n.a     n.a     n.a
  ```

- **Bad examples**: none from the work itself. The made-up ones are in part 8.

## 3. How the data will arrive

- **How will it come in?** Typed into a web app made for it.
- **If it is a file**: it is not.
- **How often**, and is there a time it must be in by? Once a day, on the day itself, and again when something is corrected. No time it must be in by.
- **How much at once?** Always the whole day: 2 rows per flowering room, 40 today (20 rooms).
- **Can a delivery be late, incomplete or missing?** A day can have every room, some, or none. A day nobody sends has no readings. It cannot be sent late: what is sent belongs to the day it is sent.
- **Is there older data to bring in too?** Open question 2.

## 4. What one row is

- **One row describes one:** side of a flowering room, on one day.
- **What tells two rows apart?** The day, the room and the room side.
- **The same one is sent again**: the new one replaces the old one, once the person has answered that it may.
- **Something was wrong and is corrected later**: the person corrects it in the web app and sends the day again, the same day. A row sent again replaces the whole row, even with fewer values.
- **Something must be deleted**: a value is cleared and the day sent again, the same day.

## 5. The columns

| Column, as it is spelled | What it means | Unit | Kind | Can it be empty? When? | Lowest and highest, or the list of values | Decimals that matter | Example |
|---|---|---|---|---|---|---|---|
| `reading_status` | whether anything was typed for the room side | | one of a list | never | `measured`, `skipped` | | `measured` |
| `date_time` | when the day was sent | | date and time | never | | | `2026-12-09T14:05:12.000000+01:00` |
| `room` | the flowering room | | one of a list | never | the flowering rooms | | `1.30` |
| `room_side` | half of the room | | one of a list | never | `left`, `right` | | `left` |
| `ec_min` | the day's lowest EC | mS/cm | number | yes, together with `ec_max` | 0.01 to 99 | 2 | `2.4` |
| `ec_max` | the day's highest EC | mS/cm | number | yes, together with `ec_min` | 0.01 to 99 | 2 | `3.15` |
| `wc_min` | the day's lowest water content | % | number | yes, together with `wc_max` | 0.01 to 99 | 2 | `48.5` |
| `wc_max` | the day's highest water content | % | number | yes, together with `wc_min` | 0.01 to 99 | 2 | `61` |

- **Columns nobody uses:** none.
- **Columns that are calculated from others**, and how: none sent. GroSens itself averages the side's 3 sensors: each value is the lowest or highest of that average over the day.
- **Columns that name something listed elsewhere**: `room`, in the list of rooms (`seed_rooms.csv`), kept by the engineer.

## 6. Dates and times

- **How are they written?** `2026-12-09T14:05:12.000000+01:00`, by the web app.
- **Whose clock is it?** The web app's, in Amsterdam's time.
- **What moment is it?** When the day was sent, not when GroSens measured. Every row of one sending has the same moment.
- **Which day does a row belong to?** The day it is sent. The lowest and highest cover the whole day, so the hour does not matter. Values typed before midnight and sent after belong to the new day: the person's to check.

## 7. When a value is missing

| What is written | What it means | In which columns it is allowed |
|---|---|---|
| nothing, left empty | not typed yet. The web app sends it as `n.a` | the four values |
| `n.a` | not read that day | the four values: EC as a pair, water content as a pair, all four in a skipped row |

## 8. What is right and what is wrong

| # | The rule | A wrong example | What the person who must correct it should read |
|---|---|---|---|
| 1 | every flowering room is there, with both its sides | 39 rows | there must be 2 GroSens readings per flowering room (seed_rooms), one per room side |
| 2 | a room side is there once | one room side twice | another GroSens reading has the same local_date, room and room_side |
| 3 | EC has its lowest and highest, or neither | `ec_min` typed, `ec_max` empty | ec_max is missing or not a number, while ec_min is there (type both or neither) |
| 4 | water content has its lowest and highest, or neither | `wc_max` typed, `wc_min` empty | wc_min is missing or not a number, while wc_max is there (type both or neither) |
| 5 | every value is from 0.01 to 99 | `0`, `100.5` | ec_min must be from 0.01 to 99 (the same for each value) |
| 6 | the lowest is not above the highest | `ec_min` 3, `ec_max` 2 | ec_min cannot be bigger than ec_max (the same for water content) |
| 7 | a skipped room side has no values | skipped, with `ec_min` 2.4 | the room side was skipped, so ec_min, ec_max, wc_min and wc_max must be empty |
| 8 | a measured room side has EC or water content | measured, all four empty | the room side was measured, so it needs ec or wc |
| 9 | what was already sent is replaced only when the person says so | the same day sent again | 40 readings of 2026-12-09 were submitted already. Overwrite them? |

- **Who corrects a refused delivery?** The person at the web app, before anything is sent: it checks first, and shows what is wrong on the cells.
- **Unusual but possible**: open question 3.
- **Different spellings that mean the same**:

  | Written | Means |
  |---|---|
  | `2,4` | `2.4` |

## 9. The web app

- **Who uses it, where, and on what?** The same kind of person who does the drip and drain walks. On what device: open question 4.
- **In what order is the work done?** One page, one line per room side, the rooms in the order they are walked: the morning rooms, then the afternoon ones, each `left` then `right`.
- **What is sent together, in one go?** The whole day, every room side, empty ones included.
- **What can the app fill in by itself?** The list of room sides, the time, and whether each was measured or skipped.
- **A row can be skipped on purpose**: any day, by leaving it empty. No reason is asked.
- **A row is still open when the person wants to send**: they may send. A room side with nothing typed becomes skipped.
- **It is sent a second time**: normal, when a value was added or corrected. It replaces that day's readings, after a question.

## 10. What should come out

- **Who will read it, and in what?**

  | Who | In what | What they want to see or decide |
  |---|---|---|
  | the growers | Excel, the daily sheet (`analytics/report.xlsx`) | the four values of each side, per room and day, next to the drip and drain readings |
  | open question 5 | Power BI (`analytics/report.pbix`) | the readings per room side and day |

- **How soon after it is sent must it be there?** Open question 5.
- **How is it summed up?** Not at all: the values as typed, per room side and day.
- **How many decimals should be shown?** 2.
- **Must rows skipped or left empty be visible?** Yes among the readings themselves, as skipped. In the daily sheet a skipped side is empty, the same as one never sent.
- **Which other data should it be seen next to**, and what do the two have in common? The journal entries: the room, the side and the day.
- **Is there a report today that it replaces?** The daily sheet's columns for GroSens, which were empty before.
- **Who must not see it?** Nobody: none of it is sensitive, so the reports in `analytics/` may be public.

## 11. Words

| Word | What it means | Words that are confused with it |
|---|---|---|
| GroSens | the sensors in the blocks of the flowering rooms, 3 per room side | device, which takes journal entries |
| GroSens reading | one room side's day: the lowest and highest EC and water content | measurement; low and high |
| Room side | half of a flowering room: `left` is benches 1 to 3, `right` benches 5 to 7 | side on its own; left or right on a bench |
| Water content | how much water a block holds, in %. WC in the column names | moisture |

- **What should this data be called?** GroSens readings.

## 12. Open questions

| # | Question | Who will find out | Answer |
|---|---|---|---|
| 1 | What goes wrong or takes too long today, what must not change, and which decisions are taken from these values? | | |
| 2 | Are there older readings to bring in, and in what layout? | | |
| 3 | Which values look wrong and are not? Can a real EC come near 99? | | |
| 4 | On what device is it typed, and where? | | |
| 5 | Who reads the Power BI report, and how soon must a day be in the reports? | | |
| 6 | A day forgotten cannot be sent the next day. Is that right? | | |

## 13. Agreed

The domain expert has read the answers back and they describe the work correctly.

| Name | Date |
|---|---|
| | |

# The engineer's part

Dataset: `grosens_readings`. Web app: `python/src/grosens_readings/`.

## Status

| Phase | State | Date |
|---|---|---|
| 1. Design | built before this form existed: the form is not agreed yet (part 13) | 2026-12-09 |
| 2. Bronze to silver | done | 2026-12-09 |
| 3. Web app | done | 2026-12-23 |
| 4. Gold | done | 2026-12-09 |
| 5. Readers | done | 2026-12-09 |
| 6. Release | in each release since `v2.0.0`; the first Submit on prod is not recorded here | 2026-12-20 |

## Design

### The source

A web app's draft, `grosens_readings.grosens`, one draft whatever the day (`source=lakebase`, `source_name=grosens`). A program of ours writes it: anything off is refused. A csv with bronze's columns in the landing volume loads too, for tests.

### The grain per layer

| Layer | One row per | |
|---|---|---|
| the draft | room side | the day being typed |
| bronze | room side, per submission | a day sent twice is there twice |
| staging | room side, of one load | |
| silver | room side and `local_date` | the latest submission |
| gold, `fct_grosens_readings` | room side and `local_date` | skipped ones included |
| gold, `fct_journal_entries__daily` | room and day | the two sides side by side |

**Business key**: `local_date`, `room`, `room_side`.

### The columns per layer

- **bronze**: part 5's columns, in that order, all text. `record_index` is the draft's only.
- **staging** adds `local_date`, from `date_time`'s text, and drops nothing. The four values are `decimal(10,2)`.
- **gold** drops `date_time`, as it says when the values were typed, not measured. The four values are `decimal(4,2)`: 0.01 to 99 stays inside the range once rounded, so gold never shows `0.00`.

### The rules

All in `stg_grosens_readings.yml`. The form's rules, by number, then those it implies:

| Form | Data test | A bad value |
|---|---|---|
| 1 | `expect_table_row_count_to_equal_other_table`, against the flowering rooms of `ref_rooms`, `factor: 2`: a change of the rooms needs nothing here | the header only; 39 rows |
| 2 | `unique_business_key_in_load_and_silver` | one room side twice |
| 3, 4 | `not_null_with_context` on each value, `where` its pair is there | `ec_max` empty or `abc`, with `ec_min` there |
| 5 | `accepted_range` on each value | `0`, `0.004`, `100.5` |
| 6 | `expect_column_pair_values_A_to_be_greater_than_B_with_context`, `or_equal` | `ec_min` above `ec_max` |
| 7, 8 | `expression_is_true_with_context`, `where` skipped, `where` measured | skipped with a value; measured without |
| 9 | `warn_overwritten_rows` | the same day again |
| implied | `reading_status` there, `measured` or `skipped` | `in_progress` |
| implied | `date_time` there, with an offset | `2026-12-09T14:05:12` |
| implied | `room` there, a flowering room of `ref_rooms` | `0.14`, a mother room |
| implied | `room_side` there, `left` or `right` | `middle` |
| implied | `row_id` unique | the pipeline's own bug |

Known hole: a value that cannot be cast passes as null when its pair is null too, such as `.` in both (`docs/REMINDERS.md`). The web app refuses it at the keystroke.

### The mapping

Staging maps nothing. The web app writes a `,` as `.`.

### Gold

- **`fct_grosens_readings`**, a fact: every row, skipped included, with `reading_status`. Primary key: the business key. Foreign key: `room` to `dim_rooms`. Read by the exposure `power_bi_report`.
- **`fct_journal_entries__daily`**, which it changes: `<side>_grosens_ec_min`, `_ec_max`, `_wc_min` and `_wc_max`. Its days start at the first day of either dataset, so with GroSens readings alone it has their rows, the journal entries' columns empty. Read by the exposure `excel_journal_entries_daily`.

### The web app

- **The draft**: 2 rows per flowering room of `ref_rooms`, in its order. Made new when it has no rows, and as the page opens once its last Submit was before today. One never sent is kept, and its next Submit is that day's.
- **`reading_status`**: every row `in_progress` until the first Submit, which sets `measured` with a value and `skipped` without, and `date_time` to one moment on every row. Set again at each Submit.
- **The page**: one grid, every column shown, only the four values editable, each cell saved as it is edited.
- **Keystrokes**: digits `0` to `9` and one separator, with at least one digit (`core/decimal_input.py`). Anything else puts the cell back as it was.

## Decisions

Newest last. By the user unless said otherwise. Only those that still hold, with what they replaced.

- 2026-12-09:
  - EC in mS/cm, water content in %. `left` is benches 1 to 3, `right` benches 5 to 7.
  - written by the web app on the day itself, at any time.
  - one grain, the room side, up to `fct_grosens_readings`; the sides side by side only in the daily sheet. Rejected: one row per room, split in staging (two silver rows would share one `row_id`).
  - the day sent whole, empty room sides included, so that a side emptied replaces its earlier row. Rejected: empty rooms left out.
  - the columns `min` and `max`, not `low` and `high`; `room_side`, not `side` or `horizontal`.
  - gold: a fact of its own, with `local_date` and no `date_time`.
  - the range 0.01 to 99 for every value, so gold never shows `0.00`. Rejected: above 0 and below 100; below 99.
  - the daily sheet's days start at the first day of any dataset it shows.
  - the web app takes the digits 0 to 9 only.
  - by Claude, confirmed: the messages; both or neither as a `not_null` on each value, which names the cell; a refused keystroke put back.
- 2026-12-10:
  - `reading_status` and `date_time` set by Submit, on every row. Rejected: set on each value typed, as nothing reads them before Submit.
  - one draft, kept after a Submit. Rejected: one per day; emptied after a Submit (a second Submit would replace the day with skipped rows).
  - a draft typed before midnight and sent after belongs to the day of the Submit.
  - gold keeps skipped rows, with `reading_status`. Before: rows with a value only.
  - the daily sheet shows no GroSens `reading_status`. Rejected: one column per side.
- 2026-12-21: a day sent again is replaced only when the user answers Overwrite. Before: replaced without a question.
- 2026-12-23: the draft is checked at Submit and the web app never reads the load.

## Log

Empty: folded into `docs/datasets/ADDING_A_DATASET.md`. The test loads and sessions of 2026-12-09 are in this file's git history.
