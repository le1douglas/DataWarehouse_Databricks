-- never create or replace: append only refuses it once the table exists
-- a change to a table that exists is an alter table, written next to its create: if not exists skips it
-- column mapping by name lets a column be dropped from an append-only table (probed in dev, 2026-12-23)

-- every column a nullable string: a dbt test reports the row instead of the insert failing
-- the load metadata columns first: also LOAD_METADATA_COLUMNS in ingest_delivery.py and dbt's load_metadata_columns var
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

-- row_id: a random uuid, new on every arrival, so the replaced-rows warning sees a row sent again
-- databricks has no index: a lookup by row_id alone reads every file, with load_id it skips to the load's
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

-- databricks enforces no key: the job writes a state only after the one before it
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
