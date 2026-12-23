-- the tables python writes and dbt does not create: bronze's, which ingest fills, and ctl_loads, the loads' states
-- - run before the setup build. the schemas are the bundle's (databricks/databricks.yml)
-- - the parameter schema_prefix: the catalog and the start of its schemas' names, dev.dev or prod.prod
-- - safe to run again: if not exists throughout. never create or replace: append only refuses it once the table exists
-- - append only (delta.appendOnly): databricks refuses an update, a delete, a truncate or an overwrite, so no row is
--   changed or removed by mistake. a drop, or turning the property off, still works: a guard against accidents, not
--   intent
-- - a change to a table that exists is an alter table, written here next to the create: if not exists skips it
--   - a column dropped needs column mapping, by name, set on the table first: a drop then changes only the table's
--     metadata, append only too (probed in dev, 2026-12-23). every table is created with it, so a column can go
--   - each alter safe to run again: the property set again, drop column if exists
-- - managed tables, on the catalog's default storage


-- the data as the source sent it:
-- - all strings and nullable: every rule is a dbt data test, which reports the row instead of failing the insert
-- - first the load metadata columns (docs/GLOSSARY.md), which every bronze table declares and the source never sends:
--   the same list as LOAD_METADATA_COLUMNS (databricks/src/load_dataset/ingest/ingest_delivery.py) and the
--   load_metadata_columns var (data_build_tool/dbt_project.yml)
-- - then the dataset's columns, the ones its source sends. a dataset a web app writes: reading_status the first of
--   them, so the first of the file's (CLAUDE.md, Data rules)
-- - no row number of the pipeline's: a row's place is the source's to give, as a column of its own, when it has one.
--   a file placed by hand has none: nothing on databricks reads a csv row's place in the file. a draft's record_index
--   is its table's key, not a column of bronze: its web app checks the draft before Submit sends it, and places a
--   failure by it there
CREATE TABLE IF NOT EXISTS IDENTIFIER(:schema_prefix || '_bronze.brnz_journal_entries') (
    row_id STRING NOT NULL COMMENT 'given by ingest, uuid(): see brnz_plants_batches',
    load_id STRING NOT NULL COMMENT 'the load that brought the row, the run id of the job load_dataset',
    reading_status STRING,
    date_time STRING,
    device STRING,
    room STRING,
    bench STRING,
    spot STRING,
    ml STRING,
    ec STRING,
    ph STRING,
    temperature STRING,
    remarks STRING
)
COMMENT 'journal entries as the web app sent them, all text'
TBLPROPERTIES ('delta.appendOnly' = 'true', 'delta.columnMapping.mode' = 'name');

-- record_index, which a table made before 2026-12-23 has
ALTER TABLE IDENTIFIER(:schema_prefix || '_bronze.brnz_journal_entries')
SET TBLPROPERTIES ('delta.columnMapping.mode' = 'name');
ALTER TABLE IDENTIFIER(:schema_prefix || '_bronze.brnz_journal_entries') DROP COLUMN IF EXISTS record_index;

-- row_id, the same in every bronze table: written here, once
-- - what it must be: unique across every bronze table and every load, new on every arrival (a row sent again gets a
--   new one, so the replaced-rows warning sees it), never changed from bronze to gold
-- - what it need not be: in order. nothing sorts by it
-- - so a random uuid, databricks' uuid() in ingest's insert. the cost: databricks has no index, so a lookup by row_id
--   alone reads every file of the table. adding load_id to the lookup lets it skip to the load's files
-- - a string: databricks has no uuid type
CREATE TABLE IF NOT EXISTS IDENTIFIER(:schema_prefix || '_bronze.brnz_plants_batches') (
    row_id STRING NOT NULL COMMENT 'given by ingest, uuid(): unique across bronze, new on every arrival, never changed',
    load_id STRING NOT NULL COMMENT 'the load that brought the row, the run id of the job load_dataset',
    room STRING,
    strain STRING,
    pp_number STRING,
    date_veg_start STRING,
    date_flower_start STRING,
    date_flower_end STRING,
    plants_number STRING
)
COMMENT 'plants batches as the file sent them, all text'
TBLPROPERTIES ('delta.appendOnly' = 'true', 'delta.columnMapping.mode' = 'name');

CREATE TABLE IF NOT EXISTS IDENTIFIER(:schema_prefix || '_bronze.brnz_grosens_readings') (
    row_id STRING NOT NULL COMMENT 'given by ingest, uuid(): see brnz_plants_batches',
    load_id STRING NOT NULL COMMENT 'the load that brought the row, the run id of the job load_dataset',
    reading_status STRING,
    date_time STRING,
    room STRING,
    room_side STRING,
    ec_min STRING,
    ec_max STRING,
    wc_min STRING,
    wc_max STRING
)
COMMENT 'grosens readings as the web app sent them, all text'
TBLPROPERTIES ('delta.appendOnly' = 'true', 'delta.columnMapping.mode' = 'name');

-- record_index, which a table made before 2026-12-23 has
ALTER TABLE IDENTIFIER(:schema_prefix || '_bronze.brnz_grosens_readings')
SET TBLPROPERTIES ('delta.columnMapping.mode' = 'name');
ALTER TABLE IDENTIFIER(:schema_prefix || '_bronze.brnz_grosens_readings') DROP COLUMN IF EXISTS record_index;


-- one row per state a load reaches (landed, accepted or refused, published or failed), append only:
-- - refused_at_ingest instead of landed: a file ingest refused, its only row, no rows in bronze
-- - its current state is its latest row
-- - written only by the job load_dataset (databricks/src/load_dataset/): a load's dbt build gets the load_id from
--   the job, never reads it
-- - read through ctl_loads__current (data_build_tool/models/control): ingest's loaded-before check, and the engineer
-- - a load reaches each state once, (load_id, state). databricks enforces no key, so the job writes a state only
--   after the one before it
-- - recorded_at: when the state was written, an instant. no default: the insert writes current_timestamp()
-- - dataset, uri, content_hash: the same on every row of a load
-- - dataset: the dataset the load belongs to, as in brnz_<dataset>
-- - uri: where the load came from, such as /Volumes/prod/prod_landing/plants_batches/...
-- - content_hash: the sha256 of what arrived, such as a file's bytes. null for a bad path: no file to hash
-- - why ingest refused a delivery, and which tests refused a load, are in the job run's task logs
CREATE TABLE IF NOT EXISTS IDENTIFIER(:schema_prefix || '_control.ctl_loads') (
    load_id STRING NOT NULL,
    dataset STRING NOT NULL,
    state STRING NOT NULL,
    recorded_at TIMESTAMP NOT NULL,
    uri STRING,
    content_hash STRING
)
COMMENT 'one row per state a load reaches, written only by the job load_dataset'
TBLPROPERTIES ('delta.appendOnly' = 'true', 'delta.columnMapping.mode' = 'name');

-- state_description, which a table made before 2026-12-23 has
ALTER TABLE IDENTIFIER(:schema_prefix || '_control.ctl_loads') SET TBLPROPERTIES ('delta.columnMapping.mode' = 'name');
ALTER TABLE IDENTIFIER(:schema_prefix || '_control.ctl_loads') DROP COLUMN IF EXISTS state_description;


-- the views of what failed in a load, dbt's until 2026-12-23: a model removed leaves its view, which dbt never drops
DROP VIEW IF EXISTS IDENTIFIER(:schema_prefix || '_control.ctl_failures__rows');
DROP VIEW IF EXISTS IDENTIFIER(:schema_prefix || '_control.ctl_failures__load');
DROP VIEW IF EXISTS IDENTIFIER(:schema_prefix || '_control.ctl_failures__ingest');
