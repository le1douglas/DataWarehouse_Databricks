# Journal entries

The filled form (`docs/datasets/ADDING_A_DATASET_FORM.md`), with the engineer's part below it. Written on 2026-12-27 from the code, the glossary and git's history, long after the dataset was built: the domain expert has not read it back yet, and what nobody has answered is under [Open questions](#12-open-questions).

| | |
|---|---|
| Domain expert | |
| Engineer | |
| Who to ask when the domain expert is away | |
| Last changed | 2026-12-27 |

## 1. The work today

- **What is this data about, and why is it collected?** The water given to the plants (the drip) and the water that runs off them (the drain): how much, its EC, its pH and its temperature. Compared, they show how much of the water given runs off.
- **How is it collected, step by step?** A person walks through a fixed set of rooms with a Bluelab OnePen, connected to the web app. At each spot they put the pen in the water, type the ml, wait for the pen's values and confirm. There are three walks:
  - **morning** and **afternoon**, 10 flowering rooms each: 4 readings per room, all at bench 4, the drip and the drain, left and right.
  - **mother**, the 2 mother rooms: 2 readings at each of a room's 10 benches, the drip and the drain, left.
- **Where is it written down now?** In the journal_entries web app.
- **What happens to it afterwards?** The growers see it in their daily sheet in Excel, and it is in the Power BI report.
- **What goes wrong, or takes too long, today?** Open question 1.
- **What should stay exactly as it is?** Open question 1.

## 2. Examples

- **A good example**, complete and correct, as the web app sends it (made up):

  ```
  reading_status  date_time                         device    room  bench  spot        ml   ec    ph    temperature  remarks
  measured        2026-12-09T09:05:12.000000+01:00  ONE-A1F0  1.30  4      drip_left   950  2.10  5.80  21.4         n.a
  skipped         2026-12-09T09:06:40.000000+01:00  n.a       1.30  4      drain_left  n.a  n.a   n.a   n.a          no runoff
  ```

- **Bad examples**: none kept from the work itself. The made-up ones are in part 8.

## 3. How the data will arrive

- **How will it come in?** Typed into a web app made for it, the EC, pH and temperature sent by the pen.
- **If it is a file**: it is not.
- **How often**, and is there a time it must be in by? One sending per walk, and again when it is corrected. How often each walk is done, and by when: open question 2.
- **How much at once?** Always a whole walk: 40 rows, in each of the three.
- **Can a delivery be late, incomplete or missing?** It is always complete: what was not measured is skipped. A day without a walk has no readings, and shows as missing in the daily sheet.
- **Is there older data to bring in too?** Open question 3.

## 4. What one row is

- **One row describes one:** reading at one position (a room, a bench and a spot), at one moment.
- **What tells two rows apart?** The day and the position: one reading per position per day.
- **The same one is sent again**: the new one replaces the old one, once the person has answered that it may.
- **Something was wrong and is corrected later**: the person deletes the reading and measures again, or corrects it on the review page, then sends the walk again, the same day.
- **Something must be deleted**: the reading is skipped and the walk sent again, the same day.

## 5. The columns

| Column, as it is spelled | What it means | Unit | Kind | Can it be empty? When? | Lowest and highest, or the list of values | Decimals that matter | Example |
|---|---|---|---|---|---|---|---|
| `reading_status` | whether the position was measured | | one of a list | never | `measured`, `unreliable` (open question 4), `skipped` | | `measured` |
| `date_time` | when the reading was confirmed or skipped | | date and time | never | | to the second | `2026-12-09T09:05:12.000000+01:00` |
| `device` | the pen that measured | | one of a list | when skipped | the devices | | `ONE-A1F0` |
| `room` | the room | | one of a list | never | the rooms | | `1.30` |
| `bench` | the bench in the room | | number | never | `4` in a flowering room, `1` to `10` in a mother room | | `4` |
| `spot` | the drip or the drain, on the left or the right | | one of a list | never | `drip_left`, `drip_right`, `drain_left`, `drain_right` | | `drip_left` |
| `ml` | how much water: the drip of 1 plant, the drain of 3 plants | ml | whole number | when skipped | 50 to 5000 | 0 | `950` |
| `ec` | the water's EC | open question 5 | number | when skipped, or unreliable | 0 to 10 | 2 | `2.10` |
| `ph` | the water's pH | | number | when skipped, or unreliable | 0 to 14 | 2 | `5.80` |
| `temperature` | the water's temperature | open question 5 | number | when skipped, or unreliable | 0 to 50 | 2, the pen's is taken with 1 | `21.4` |
| `remarks` | the person's own comment | | text | always | | | `no runoff` |

- **Columns nobody uses:** none known.
- **Columns that are calculated from others**, and how: none sent. The daily sheet calculates the drain per plant (the drain divided by 3) and the drain percentage (the drain per plant divided by the drip).
- **Columns that name something listed elsewhere**: `room` and its number of benches (`seed_rooms.csv`) and `device` (`seed_devices.csv`), kept by the engineer. A new pen must be added before its first walk.

## 6. Dates and times

- **How are they written?** `2026-12-09T09:05:12.000000+01:00`, by the web app.
- **Whose clock is it?** The web app's, in Amsterdam's time, not the pen's.
- **What moment is it?** When the person confirmed the reading, or skipped it.
- **Which day does a row belong to?** The day it was confirmed, not the day the walk was sent. A walk that passes midnight has two days in it.

## 7. When a value is missing

| What is written | What it means | In which columns it is allowed |
|---|---|---|
| nothing, left empty | not filled in yet. The web app sends it as `n.a` | `remarks` |
| `n.a` | not taken | `device`, `ml`, `ec`, `ph` and `temperature` of a skipped row; `ec`, `ph` and `temperature` of an unreliable one; `remarks` |

## 8. What is right and what is wrong

| # | The rule | A wrong example | What the person who must correct it should read |
|---|---|---|---|
| 1 | a walk is 40 readings | 39 rows | there must be 40 journal entries (10 rooms with 4 measurements each) |
| 2 | a position is measured once a day | one position twice | another journal entry has the same local_date and absolute_position |
| 3 | the ml is a whole number from 50 to 5000 | `45`, `2x` | ml must be between 50 and 5000; ml is missing or not a whole number |
| 4 | the EC is from 0 to 10 | `12` | ec must be between 0 and 10 |
| 5 | the pH is from 0 to 14 | `15` | ph must be between 0 and 14 |
| 6 | the temperature is from 0 to 50 | `51` | temperature must be between 0 and 50 |
| 7 | a measured reading has its ml, EC, pH and temperature | measured, no `ec` | ec is missing or not a number (the same for each value) |
| 8 | a reading is unreliable only below 300 ml, when the pen can be dry | unreliable, 400 ml | ec, ph and temperature are n.a, which is allowed only below 300 ml |
| 9 | a skipped reading has no values | skipped, with `ml` 950 | the room was skipped, so ml, ec, ph and temperature must be n.a or empty |
| 10 | a flowering room is measured only at bench 4 | room `1.30`, bench `5` | a flowering room is measured only at bench 4 |
| 11 | the room, the bench and the spot exist | bench `11` | this room, bench and relative position are not in ref_absolute_positions |
| 12 | the pen is a known one, and is named unless the reading is skipped | a pen not in the list | device is not in seed_devices |
| 13 | what was already sent is replaced only when the person says so | the same walk sent again that day | 40 readings of 2026-12-09 were submitted already. Overwrite them? |

- **Who corrects a refused delivery?** The person at the web app, before anything is sent: it checks first, and shows what is wrong on the cells of the review page.
- **Unusual but possible**: no runoff, so no drain to measure: skipped, with a remark. Others: open question 6.
- **Different spellings that mean the same**: none. The web app writes the values itself.

## 9. The web app

- **Who uses it, where, and on what?** The person who walks the rooms, in the rooms, connected to the pen. On what device: open question 7.
- **In what order is the work done?** Room by room, in the order the rooms are walked. In a room: drip left, drip right, drain left, drain right; in a mother room, bench by bench. A room completed opens the next one, and any room or spot can be chosen by hand.
- **What is sent together, in one go?** One whole walk, after its review.
- **What can the app fill in by itself?** The positions, the pen's name, the EC, pH and temperature it streams, and the time. The person types the ml and, if they want, a remark.
- **A row can be skipped on purpose**: any time, one position at a time. A remark is optional.
- **A row is still open when the person wants to send**: they cannot. The review opens only when every position is confirmed or skipped.
- **It is sent a second time**: when a reading was corrected or measured again that day. It replaces that day's readings, after a question.

## 10. What should come out

- **Who will read it, and in what?**

  | Who | In what | What they want to see or decide |
  |---|---|---|
  | the growers | Excel, the daily sheet (`analytics/report.xlsx`) | one line per flowering room per day: the drip and the drain of each side, and the drain percentage |
  | open question 8 | Power BI (`analytics/report.pbix`) | the readings one by one |

- **How soon after it is sent must it be there?** Open question 8.
- **How is it summed up?** Per room and day in the daily sheet, each reading in its own column. Every flowering room has a line for every day, measured or not. The mother rooms are not in the daily sheet.
- **How many decimals should be shown?** 2 for EC, pH and temperature, none for the ml; the drain percentage to 0.1 %.
- **Must rows skipped or left empty be visible?** Yes: `skipped`, and `missing` in the daily sheet for a position without a reading that day.
- **Which other data should it be seen next to**, and what do the two have in common? The plants batch flowering in the room that day, with its strain, and the GroSens readings of the same room, side and day.
- **Is there a report today that it replaces?** Open question 8.
- **Who must not see it?** Nobody: none of it is sensitive, so the reports in `analytics/` may be public.

## 11. Words

| Word | What it means | Words that are confused with it |
|---|---|---|
| Journal entry | one measurement taken on a walk, with its volume, EC, pH and temperature | |
| Walk | one pass through a fixed set of rooms: morning, afternoon or mother | daily walk, round, session |
| Drip | the water given to the plants | |
| Drain | the water that ran off them | |
| Device | the instrument that took the measurement, such as the pen | sensor |
| Bench | the growing table in a room | table |
| Spot | the drip or the drain, left or right, as it is sent. The warehouse calls the place a relative position | position, location |

- **What should this data be called?** Journal entries.

## 12. Open questions

| # | Question | Who will find out | Answer |
|---|---|---|---|
| 1 | What goes wrong or takes too long today, what must not change, and which decisions are taken from these values? | | |
| 2 | Is each walk done every day, weekends included? By when must it be sent? | | |
| 3 | Are there older readings to bring in, and in what layout? | | |
| 4 | A dry pen below 300 ml gives no EC, pH or temperature. Must the ml be kept, as unreliable? Today the web app cannot confirm such a reading: it can only be skipped, and its ml is lost | | |
| 5 | The units: EC in mS/cm and temperature in °C? They are written nowhere for this dataset | | |
| 6 | Which values look wrong and are not? Is a drip or a drain below 50 ml possible? | | |
| 7 | On what device is it used, and does every room have a connection? | | |
| 8 | Who reads the Power BI report, how soon must a walk be in the reports, and did the daily sheet replace an older one? | | |

## 13. Agreed

The domain expert has read the answers back and they describe the work correctly.

| Name | Date |
|---|---|
| | |

# The engineer's part

Dataset: `journal_entries`. Web app: `python/src/journal_entries/`.

## Status

| Phase | State | Date |
|---|---|---|
| 1. Design | built before the guide and this form existed: the form is not agreed yet (part 13) | |
| 2. Bronze to silver | done, on Databricks | 2026-12-14 |
| 3. Web app | done; `unreliable` is not in it (open question 4) | 2026-12-23 |
| 4. Gold | done, on Databricks | 2026-12-14 |
| 5. Readers | done | |
| 6. Release | released | |

## Design

### The source

A web app's drafts, one per walk: `journal_entries.morning`, `.afternoon` and `.mother` (`source=lakebase`, `source_name` the walk). A program of ours writes them: anything off is refused, and only the spot is mapped. A csv with bronze's columns in the landing volume loads too, for tests.

### The grain per layer

| Layer | One row per | |
|---|---|---|
| a draft | position of the walk | |
| bronze | position, per submission | a walk sent twice is there twice |
| staging | position, of one load | |
| silver | position and `local_date` | the latest submission |
| gold, `fct_journal_entries` | position and `local_date` | skipped ones included |
| gold, `fct_journal_entries__daily` | flowering room and day | every day, measured or not, up to the Sunday of the latest week |

**Business key**: `local_date`, `absolute_position`, both derived in staging. Not `date_time`: a walk done again has new times.

### The columns per layer

- **bronze**: `reading_status`, `date_time`, `device`, `room`, `bench`, `spot`, `ml`, `ec`, `ph`, `temperature`, `remarks`, all text. `record_index` is the drafts' only.
- **staging** adds `local_date`, from `date_time`'s text, and `absolute_position`, from `room`, `bench` and `spot`, which it drops. `ml` is `int`; `ec`, `ph` and `temperature` are `decimal(10,2)`.
- **gold** cuts `date_time` to the second, and has `ec`, `ph` and `temperature` as `decimal(4,2)`: each range's ends stay inside it once rounded. It adds `pp_number`.

### The rules

All in `stg_journal_entries.yml`. The form's rules, by number, then those it implies:

| Form | Data test | A bad value |
|---|---|---|
| 1 | `expect_table_row_count_to_equal`, 40 written by hand: it does not follow the rooms (`docs/REMINDERS.md`) | the header only; 39 rows |
| 2 | `unique_business_key_in_load_and_silver` | one position twice |
| 3 | `not_null_with_context` where measured or unreliable, `accepted_range` | `2x`; `49`, `5001` |
| 4, 5, 6 | `accepted_range` on each | `10.01`; `14.01`; `50.01` |
| 7 | `not_null_with_context` on `ec`, `ph` and `temperature`, `where` measured | measured, `ec` empty or `abc` |
| 8 | `expression_is_true_with_context` on `ml`, `< 300`, `where` unreliable | unreliable, 300 ml |
| 9 | `expression_is_true_with_context`, `where` skipped | skipped, `ml` 950 |
| 10 | `expression_is_true_with_context` on `absolute_position`: the daily sheet drops the bench, so a second one would mix two readings. Bench 4 is in the web app's `WALKS` too (`settings.py`) | `1.30`, bench 5 |
| 11 | `not_null_with_context`, `relationships_with_context` on `ref_absolute_positions` | spot `middle`; bench 11 |
| 12 | `not_null_with_context` unless skipped, `relationships_with_context` on `ref_devices` | an unknown pen |
| 13 | `warn_overwritten_rows` | the same walk again that day |
| implied | `reading_status` there, `measured`, `unreliable` or `skipped` | `in_progress` |
| implied | `date_time` there, with an offset | `2026-12-09T09:05:12` |
| implied | `row_id` unique | the pipeline's own bug |

Known gaps:
- rule 1 with rules 2 and 11 does not say that each position expected is there: 40 other valid ones pass (`docs/REMINDERS.md`).
- the mock pen, `MOCK`, is a known device, in prod too: a walk sent with it is published as any other.

### The mapping

| Sent | Becomes | Why |
|---|---|---|
| `drip_left`, `drip_right` | `front_left_up`, `front_right_up` | the warehouse's relative position: always front, the drip is up |
| `drain_left`, `drain_right` | `front_left_down`, `front_right_down` | the drain is down |

### Gold

- **`fct_journal_entries`**, a fact: every row, skipped included, with `reading_status`. Primary key: the business key. Foreign keys: `absolute_position`, `device`, and `pp_number`, the plants batch flowering in the room on `local_date`, null when there is none. Read by the exposure `power_bi_report`.
- **`fct_journal_entries__daily`**, the daily sheet: the flowering rooms only, the drip and the drain of each side in columns, `missing` where there is no reading. Read by the exposure `excel_journal_entries_daily`, by its columns' names. With journal entries alone, the GroSens columns are empty; without plants batches, `pp_number` and `strain` are.

### The web app

- **The drafts**: one per walk, 40 rows, the rooms from `ref_rooms` by stage and room time, in its order (`WALKS`, `settings.py`). Made new when it has no rows, and as the page opens once its last Submit was before today. One never sent goes on.
- **`reading_status`**: a row is `in_progress` until it is confirmed (`measured`) or skipped, which also sets its `date_time`. Confirm needs the ml and the pen's three values. The app never writes `unreliable`: staging accepts it, nothing sends it.
- **The pages**: the walk (`pages/walk/`), a card per position; then the review (`pages/walk_review/`), the shared grid with Submit, where the values, the device and the remarks can be edited as typed. Staging judges them.
- **The pen**: Bluelab OnePen over Bluetooth, in the browser (`core/pens/one_pen.py`). Its values are kept only for the selected position, and emptied when another is selected.
- **Settings**, for tests: the mock pen, and a review allowed before the walk is complete.

## Decisions

Newest last. Gathered on 2026-12-27 from git's history, where the reasons and the rejected options are mostly not recorded. The dates are the commits'.

- 2026-11-06 to 2026-11-09: the spot split into a relative position, and the place a single `absolute_position`, made from the room, the bench and the relative position.
- 2026-11-10: values stay precise in silver and are rounded in gold.
- 2026-11-13: each reading gets the plants batch flowering in its room that day.
- 2026-11-18: one reading per position per day; the daily sheet shows days without readings; `remarks` added.
- 2026-11-19: `reading_status` added, saying why a value is missing.
- 2026-12-04: no review before the walk is complete.
- 2026-12-21: readings already sent are replaced only when the user answers Overwrite.
- 2026-12-23: the walk is checked at Submit and the web app never reads the load. By the owner: a draft stays editable while its load runs.
- 2026-12-24: a flowering room's reading at a bench other than 4 is refused, and an ml below 50, so that the drain percentage fits its column.

## Log

Empty.
