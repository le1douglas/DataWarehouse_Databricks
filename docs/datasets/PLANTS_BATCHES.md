# Plants batches

The filled form (`docs/datasets/ADDING_A_DATASET_FORM.md`), with the engineer's part below it. Written on 2026-12-27 from the code, the glossary and git's history, after the dataset was built: the domain expert has not read it back yet, and what nobody has answered is under [Open questions](#12-open-questions).

| | |
|---|---|
| Domain expert | |
| Engineer | |
| Who to ask when the domain expert is away | |
| Last changed | 2026-12-27 |

## 1. The work today

- **What is this data about, and why is it collected?** The planning of the plants batches: which plants grow in which flowering room, and from when to when. It tells which plants a measurement in a room belongs to.
- **How is it collected, step by step?** A person keeps it in a file, one line per batch. Who, and how a batch gets its PP number: open question 1.
- **Where is it written down now?** In that file. In which program: open question 2.
- **What happens to it afterwards?** Each drip and drain reading gets the batch flowering in its room that day. The growers see the batch and its strain in their daily sheet in Excel, and the batches are in the Power BI report.
- **What goes wrong, or takes too long, today?** Open question 1.
- **What should stay exactly as it is?** Open question 1.

## 2. Examples

- **A good example**, complete and correct (made up):

  ```
  room,strain,pp_number,date_veg_start,date_flower_start,date_flower_end,plants_number
  0.31,WTF,PP000366,12/09/2026,30/09/2026,08/12/2026,1000
  0.32,WTF,PP-000367,12/09/2026,30/09/2026,08/12/2026,950
  ```

- **Bad examples**: none kept from the work itself. The made-up ones are in part 8.

## 3. How the data will arrive

- **How will it come in?** A file somebody makes.
- **If it is a file**: a csv with a header row, a comma between the columns, UTF-8. The program that makes it, and whether its layout can change: open question 2.
- **How often**, and is there a time it must be in by? Open question 3.
- **How much at once?** At least one row. The usual number: open question 3.
- **Can a delivery be late, incomplete or missing?** Until a batch is delivered, the readings of its room have no batch. They get it once it is, the older ones too.
- **Is there older data to bring in too?** Open question 3.

## 4. What one row is

- **One row describes one:** plants batch, with its planned dates.
- **What tells two rows apart?** The PP number.
- **The same one is sent again**: the new one replaces the old one, only when the load is told that it may. That covers the whole file.
- **Something was wrong and is corrected later**: the person corrects the file, and it is loaded again.
- **Something must be deleted**: not possible today. A batch left out of a later file stays in the warehouse (open question 4).

## 5. The columns

| Column, as it is spelled | What it means | Unit | Kind | Can it be empty? When? | Lowest and highest, or the list of values | Decimals that matter | Example |
|---|---|---|---|---|---|---|---|
| `room` | the room the batch flowers in | | one of a list | never | the flowering rooms | | `1.30` |
| `strain` | the variety of the plants | | text | never | at most 50 characters | | `WTF` |
| `pp_number` | what the grower calls the batch | | text | never | `PP-` and six digits | | `PP-000366` |
| `date_veg_start` | the planned start of the vegetative stage | | date | never | before `date_flower_start` | | `12/09/2026` |
| `date_flower_start` | the planned start of the flowering stage | | date | never | before `date_flower_end` | | `30/09/2026` |
| `date_flower_end` | the planned end of the flowering stage | | date | never | after `date_flower_start` | | `08/12/2026` |
| `plants_number` | how many plants the batch has | plants | whole number | never | 1 to 2000 | 0 | `1000` |

- **Columns nobody uses:** open question 5.
- **Columns that are calculated from others**, and how: none.
- **Columns that name something listed elsewhere**: `room`, in the list of rooms (`seed_rooms.csv`), kept by the engineer. The strains are in no list: two spellings are two strains.

## 6. Dates and times

- **How are they written?** `30/09/2026`, day first. `2026-09-30` is read too.
- **Whose clock is it?** None: they are days, without a time.
- **What moment is it?** The day as planned, not as it happened. The days a stage really started or ended are not recorded.
- **Which day does a row belong to?** A batch flowers from its start to its end, both days included.

## 7. When a value is missing

| What is written | What it means | In which columns it is allowed |
|---|---|---|
| nothing, left empty | forgotten | none |
| `n.a` | the same as empty | none |

## 8. What is right and what is wrong

| # | The rule | A wrong example | What the person who must correct it should read |
|---|---|---|---|
| 1 | the file has at least one batch | the header only | the file must have at least one row |
| 2 | a PP number is there once | `PP000366` and `PP-000366` | another plants batch in this file has this pp_number |
| 3 | a PP number is PP and six digits | `PP366` | pp_number is not PP and six digits, such as PP000366 or PP-000366 |
| 4 | the room is a flowering room | `0.14`, a mother room; `1.3` for `1.30` | room is not a flowering room in seed_rooms |
| 5 | a room has one flowering batch at a time: one cannot start on the day another ends | a batch to 08/12, the next from 08/12 | another plants batch in this room, in this load or in silver, flowers on some of these dates, or ends or starts the same day |
| 6 | the flowering stage starts after the vegetative stage | flowering on 01/09, vegetative on 12/09 | date_flower_start must be later than date_veg_start |
| 7 | the flowering stage ends after it starts | both on 30/09 | date_flower_end must be later than date_flower_start |
| 8 | every date is a real one | `31/02/2026`, `1/9/2026` | date_veg_start is missing or not a date as dd/mm/yyyy (the same for each date) |
| 9 | a batch has 1 to 2000 plants, a whole number | `0`, `1.200` | plants_number must be between 1 and 2000; plants_number is missing or not a whole number |
| 10 | a strain has at most 50 characters | a sentence | strain is longer than 50 characters |
| 11 | every column is filled in | no `strain` | strain is missing (the same for each column) |
| 12 | a batch already in the warehouse is replaced only when the load is told that it may | the same PP number in a later file | this row overwrites the row with the same key in silver |

- **Who corrects a refused delivery?** The person who keeps the file. They do not see the message themselves: the engineer reads it in the load's log and passes it on.
- **Unusual but possible**: open question 5.
- **Different spellings that mean the same**:

  | Written | Means |
  |---|---|
  | `PP000366` | `PP-000366` |
  | `30/09/2026` | `2026-09-30` |

## 9. The web app

Not needed today: the data comes in a file.

## 10. What should come out

- **Who will read it, and in what?**

  | Who | In what | What they want to see or decide |
  |---|---|---|
  | the growers | Excel, the daily sheet (`analytics/report.xlsx`) | the batch and the strain flowering in each room on each day |
  | open question 6 | Power BI (`analytics/report.pbix`) | the readings per batch, strain or dates |

- **How soon after it is sent must it be there?** Open question 6.
- **How is it summed up?** Not at all: one line per batch.
- **How many decimals should be shown?** None: no column has any.
- **Must rows skipped or left empty be visible?** There are none. A room without a flowering batch that day shows no batch.
- **Which other data should it be seen next to**, and what do the two have in common? The journal entries: the room, and a day on which the batch flowers. In the daily sheet the GroSens readings of that room and day are on the same line.
- **Is there a report today that it replaces?** Open question 6.
- **Who must not see it?** Nobody: none of it is sensitive, strains and PP numbers included, so the reports in `analytics/` may be public.

## 11. Words

| Word | What it means | Words that are confused with it |
|---|---|---|
| Plants batch | a group of plants of one strain, grown together in one room, with its planned dates | plant, crop, cycle |
| PP number | what the grower calls a plants batch: `PP-` and six digits | batch id |
| Strain | the variety of the plants | cultivar |
| Vegetative stage | the plants grow leaves and stems, before they flower | |
| Flowering stage | from the start of flowering to the harvest | bloom |
| Planned date | a date as the grower expects it | actual date |

- **What should this data be called?** Plants batches.

## 12. Open questions

| # | Question | Who will find out | Answer |
|---|---|---|---|
| 1 | Who keeps the planning, how does a batch get its PP number, what goes wrong today, and what must not change? | | |
| 2 | In which program is the file kept? Excel can turn room `1.30` into `1.3`, and with Dutch settings puts `;` between the columns: both are refused | | |
| 3 | How often does the planning change, how many batches are in one file, and are there older ones to bring in? Does each file hold every batch, or only the new and changed ones? | | |
| 4 | A batch cancelled or numbered wrongly: how should it leave the warehouse? | | |
| 5 | Which columns are not needed, and which values look wrong and are not? Can a batch have more than 2000 plants, or be spread over two rooms? | | |
| 6 | Who reads the Power BI report, how soon must a change be in the reports, and is there a report it replaces? | | |
| 7 | May the strains and PP numbers be public? | the owner | Yes, none of the data is sensitive (2026-12-27) |
| 8 | When the real dates differ from the planned ones, is the file corrected? If not, a reading near the start or the end gets the wrong batch, or none | | |

## 13. Agreed

The domain expert has read the answers back and they describe the work correctly.

| Name | Date |
|---|---|
| | |

# The engineer's part

Dataset: `plants_batches`. No web app.

## Status

| Phase | State | Date |
|---|---|---|
| 1. Design | built before the guide and this form existed: the form is not agreed yet (part 13) | |
| 2. Bronze to silver | done, on Databricks; overlapping dates refused since 2026-12-22 | 2026-12-14 |
| 3. Web app | not needed | |
| 4. Gold | done, on Databricks | 2026-12-14 |
| 5. Readers | done | |
| 6. Release | released | |

## Design

### The source

A csv put in the landing volume by hand, `/Volumes/<catalog>/<catalog>_landing/plants_batches/`, and `load_dataset` started by hand (`source=file`). A person writes it: only what is unambiguous is mapped, anything else is refused and fixed in the file.

A file with a PP number silver already has needs `allow_overwrite=true`, even when that row did not change.

### The grain per layer

| Layer | One row per | |
|---|---|---|
| the csv, bronze | plants batch, per file | a batch sent twice is there twice |
| staging | plants batch, of one load | |
| silver | plants batch | the latest file's; a batch missing from it stays |
| gold, `dim_plants_batches` | plants batch | |

**Business key**: `pp_number`.

### The columns per layer

- **bronze**: part 5's columns, all text.
- **staging** adds and drops nothing. The dates are `date`, `plants_number` is `int`, the rest `string`.
- **gold** adds `room_time`, from `dim_rooms`.

### The rules

All in `stg_plants_batches.yml`. The form's rules, by number, then those it implies:

| Form | Data test | A bad value |
|---|---|---|
| 1 | `expect_table_row_count_to_be_between`, at least 1 | the header only |
| 2 | `unique_business_key_in_load_and_silver` | `PP000366` and `PP-000366` |
| 3 | `expect_column_values_to_match_regex_with_context` | `PP366`, `pp-000366` |
| 4 | `relationships_where_with_context` on `ref_rooms`, `assigned_stage = 'flowering'` | `0.14`, `1.3` |
| 5 | `non_overlapping_dates_in_load_and_silver` by `room`, against silver as it would be after the load. Gold relies on it: at most one batch per room and day | a batch starting the day another ends |
| 6, 7 | `expect_column_pair_values_A_to_be_greater_than_B_with_context` | the same day in both |
| 8 | `not_null_with_context` on each date, after the cast | `31/02/2026`, `1/9/2026` |
| 9 | `not_null_with_context`, `accepted_range` | `0`, `2001`, `abc` |
| 10 | `expect_column_values_to_match_regex_with_context` | 51 characters |
| 11 | `not_null_with_context` on each column | an empty cell |
| 12 | `warn_overwritten_rows` | the same PP number in a later file |
| implied | `row_id` unique | the pipeline's own bug |

### The mapping

| Sent | Becomes | Why |
|---|---|---|
| `PP000366` | `PP-000366` | the same number, written both ways |
| `30/09/2026` | `2026-09-30` | the cast reads only year first. A regex per column, to become a macro (`docs/REMINDERS.md`) |

Spaces are not trimmed: `strain` keeps them, and a room, a PP number or a `dd/mm/yyyy` date with one before or after it is refused. The cast ignores them in a number.

### Gold

- **`dim_plants_batches`**, a dimension: every row. Primary key: `pp_number`. No foreign key on `room`: with one to `dim_rooms`, the daily sheet had two routes to it, and Power BI turned one off. Read by the exposure `power_bi_report`.
- **`fct_journal_entries`**, which it changes: `pp_number`, the batch flowering in the room on `local_date`. Null without a batch.
- **`fct_journal_entries__daily`**, which it changes: `pp_number` and `strain`, the same way. Read by the exposure `excel_journal_entries_daily`.

Both facts are built again at each load of plants batches, so a changed planning also changes the batch of older readings.

## Decisions

Newest last. Gathered on 2026-12-27 from git's history, where the reasons and the rejected options are mostly not recorded. The dates are the commits'.

- 2026-11-13: a dimension, before that a fact. Each journal entry gets the batch flowering in its room that day.
- 2026-12-22: flowering dates that overlap or touch in a room are refused, within a file and against silver. The owner had called it a gap to fix on 2026-12-14.

## Log

Empty.
