# GroSens readings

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
- **Can a submission be late, incomplete or missing?** A day can have every room, some, or none. A day nobody sends has no readings. It cannot be sent late: what is sent belongs to the day it is sent.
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

- **Who corrects a refused submission?** The person at the web app, before anything is sent: it checks first, and shows what is wrong on the cells.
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
  | open question 5 | Power BI (`analytics/report.pbip`) | the readings per room side and day |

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

The domain expert has read the answers back and they describe the work correctly. The [open questions](#12-open-questions) are not part of it: they are still to be answered.

| Name | Date |
|---|---|
| The domain expert | not recorded |
