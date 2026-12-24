# Data Warehouse

A warehouse for sensor measurements taken in the growing rooms, built so that bad data is never published: what fails is refused, and fixed where it came from.

## Language

### Measurements

**Journal entry**:
One measurement recorded in the Bluelab edenic app, with its volume, EC, pH and temperature.

**Device**:
The instrument that took a journal entry, such as `ONE-A1F0` for a Bluelab OnePen.
_Avoid_: Subject, sensor

**Key**:
What identifies a row of any dataset, such as a journal entry or a plants batch: an identifier it is given when it is received, unique across every dataset, that never changes and follows it through every layer.
_Avoid_: Business key, which identifies the thing a row describes, not the row.

**Business key**:
The columns that identify one real-world thing in a dataset. The same thing can arrive more than once, each time as a new row with its own key: the newest replaces the older one, so silver holds one row per business key. It is enforced by dbt, not by database constraints.
_Avoid_: Primary key, which is the key; natural key

**Room**:
A growing room, such as `1.30`: where a journal entry was measured, or where a plants batch is grown. Each room has an assigned stage, such as flowering, and a number of benches.

**Bench**:
The growing table in a room that a journal entry was measured at. A room usually has 7.
_Avoid_: Table, which is an SQL keyword

**Relative position**:
Where on the bench a journal entry was measured: `front` or `back`, `left` or `right`, `up` or `down`, such as `front_left_up`. The bench itself is separate. The source sends it as a spot, such as `drip_left`: always front, `drip` (the solution given to the plants) is up and `drain` (the solution that ran off them) is down.
_Avoid_: Spot, which is the source's column; drip or drain and side, the columns it replaced; position, location

**Absolute position**:
The place in the real world where a journal entry was measured: its room, its bench and its relative position, such as `1.30_4_front_left_up`. Every one that exists is generated from the rooms, their number of benches and the relative positions.
_Avoid_: Spot, position, location

**Walk**:
The journal entries web app's draft, and only its: the word belongs to that web app, never to what every web app shares, which is a draft. One pass through a set of rooms, in a fixed order, to measure the journal entries of each: the room open in the web app, and every journal entry confirmed on the way. The walk is chosen before the pen is connected, and each walk is a draft of its own, its own table in the web apps' database, which holds one pass, its latest version. A walk submitted again the same day replaces that day's readings when the user answers Overwrite. There are three:
- the morning walk and the afternoon walk, through the rooms whose room time is morning or afternoon: 4 journal entries per room, all at bench 4, one at each of its relative positions measured
- the mother walk, through the two mother rooms: 2 journal entries at each of the 10 benches of a room

_Avoid_: Daily walk, as there is more than one a day; round, session, visit; walk for another web app's draft, or for drafts in general

**Room time**:
The part of the day a room is measured in: `morning`, `afternoon`, or `all_day` for the mother rooms. It decides which walk a room is in.

### Plants batches

**Plants batch**:
A group of plants of one strain, grown together in one room, with its planned timeline: when it starts the vegetative stage, and when it starts and ends the flowering stage.
_Avoid_: Plant, which is one of the plants in it; crop, cycle

**PP number**:
What the grower calls a plants batch, such as `PP-000366`: `PP-` and six digits. One plants batch has one PP number, and it is the business key of a plants batch: a plants batch sent again with the same PP number replaces the earlier one.
_Avoid_: Batch id, which suggests the key

**Strain**:
The variety of the plants in a plants batch, such as `WTF`.
_Avoid_: Cultivar

**Vegetative stage**:
The stage in which plants grow leaves and stems before they flower.
_Avoid_: Veg, except in column names

**Flowering stage**:
The stage after the vegetative stage, from the start of flowering until the plants batch is harvested. Only a room whose assigned stage is flowering can hold a plants batch. While a plants batch is flowering, no other batch is planned in its room with the same flowering dates.
_Avoid_: Bloom

**Local date**:
The day of a reading as the source wrote it, in the source's own zone. Every day the warehouse counts is this one: one reading per position per local date, the business key of a journal entry, and the plants batch flowering on it. It can differ from the day in Europe/Amsterdam when the source is elsewhere.

**Planned date**:
A date of a plants batch's timeline, as the grower expects it, not as it happened. The dates a stage really started or ended are not recorded yet.
_Avoid_: Measured, actual date

### GroSens readings

**GroSens**:
The sensors in the blocks of the flowering rooms, measuring EC and water content: 3 on each room side, one on each of its benches. A person reads their values off GroSens and types them into the grosens_readings web app.
_Avoid_: Device, which takes journal entries

**GroSens reading**:
One room side's day as GroSens reports it: the min and max EC, and the min and max water content, each of the average of the side's 3 sensors over the day. Typed in on the day itself, at any time. EC or water content may be missing, but each comes as a pair, min and max. The day is sent whole, every flowering room side, empty ones included, and sent again the same day it replaces that day's readings. Its business key is the room, the room side and the local date.
_Avoid_: Measurement; low and high (the columns are min and max)

**Room side**:
Half of a flowering room, as GroSens divides it: `left` is benches 1 to 3, `right` benches 5 to 7.
_Avoid_: Side on its own, which the relative position replaced; horizontal, which is left or right on a bench

**Water content**:
How much water a block holds, in %. WC in column names.
_Avoid_: Moisture

### Layers

**Dataset**:
One kind of data received from a source, such as the journal entries. It is the same dataset in every layer, even though its structure changes from one layer to the next.
_Avoid_: Token

**Bronze**:
The store of all accepted raw data, exactly as received from the sources. It has meaning on its own.

**Staging**:
Bronze with its values converted to their types, and whatever a source needs mapped or fixed automatically. A value that cannot be converted is empty here, so a data test reports it.

**Silver**:
The published result. It changes only when staging passes every data test, and until then keeps its last good version.

**Audit**:
What failed in a load: which data tests, and on how many rows, in its run's task logs; why ingest refused a delivery in its `ingest` task's log. Nothing of it is stored. A web app's draft is checked before it is sent (Check), so its user never reads a load's audit.

**Snapshot**:
The record of every value the rows of one table have had, kept by the warehouse itself: one version per change, in the same shape as the table it records.
_Avoid_: SCD, slowly changing dimension, history table

**Version**:
One state of a row in a snapshot, valid from the build that first saw it until the build that saw it change or disappear.

### Checking a file

**Data test**:
A check on the content of the data that must pass before silver is published.
_Avoid_: Test on its own, which can also mean a unit or integration test of the code

**Draft**:
What a web app's user sees and works on directly: its rows, saved in the web apps' database, Lakebase's Postgres, in a table of its own, `<dataset>.<draft>`, such as `journal_entries.morning` or `grosens_readings.grosens`. A web app has one or more, each named. A draft lives only in the web apps: when it is submitted, what it holds enters the warehouse, where it is a load. What a web app's draft is to its user is the web app's own word, such as a walk in journal entries.
_Avoid_: Walk, which is journal entries' only; form, submission

**Check**:
A web app's draft judged at Submit by the warehouse's own data tests of its staging, on the warehouse's engine, before anything is sent: each failing row shown on the draft, the draft as a whole for a test that names no row. Only a draft that passes becomes a load, which judges it again with the same tests. It advises; the load decides.
_Avoid_: Validation, which suggests rules of the web app's own

**Load**:
One delivery of one dataset going into the warehouse, a file in its landing volume or a web app's draft: it is landed in bronze, judged, and either accepted or refused. Each load has a `load_id`, and its states are in `control.ctl_loads`, one row each: the latest is its current state, in `control.ctl_loads__current`.
_Avoid_: Upload

**Load metadata columns**:
The columns bronze adds to every row of every dataset, which the source never sends: `row_id` (the row) and `load_id` (its load). They are filled when the load lands, and every bronze table declares them first. A row's place in what the source sent is not one of them: it is the source's to give, as a column of the dataset's own, and a file placed by hand has none. Nothing to do with OpenMetadata.
_Avoid_: Generated columns, system columns (Postgres terms for something else), audit columns, load columns

**Refused**:
What happens to a delivery that fails a data test: none of it reaches silver, and it is fixed where it came from. A web app's draft was checked first, so its refusal is a bug for the engineer, and its user is not told. One bad row refuses the whole delivery. Bronze keeps it, as the record of what arrived. A delivery ingest cannot take (a name that is not a file in the dataset's landing volume or a draft's table, content sent before, a file not parsable, columns that do not match bronze) is refused before bronze, state `refused_at_ingest`: it has a `load_id` and no rows, the reason in the `ingest` task's log.
_Avoid_: Rejected, flagged

**File failure**:
A failure of the delivery as a whole, such as too few rows, with no line to point at: a test that returns no `row_id`. In a check, it shows above the draft.
