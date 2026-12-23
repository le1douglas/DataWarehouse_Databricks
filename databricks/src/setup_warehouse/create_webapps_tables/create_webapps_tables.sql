-- the web apps' tables, in their own database (lakebase's postgres), and what their app may do with them
-- - run by webapps_tables.py as the pipeline's service principal, which owns them: postgres lets only the owner
--   alter or drop a table. the app reads and writes rows
-- - safe to run again: if not exists throughout, and a grant given again changes nothing. an app made again has a new
--   service principal, which gets its grants here
-- - a change to a table that exists is an alter table, written here next to the create: if not exists skips it
-- - {webapps_principal}: the application id of the app's service principal, its role's name, filled in by the script
create schema if not exists webapps;

-- the settings a person changes while the app runs (python/src/_shared/persistent_setting.py), and the day of each
-- walk's last Submit, <dataset>.<walk>.last_submitted_on (python/src/_shared/core/database/walk_rows.py)
create table if not exists webapps.settings (
    key text primary key,
    value jsonb not null,
    saved_at timestamptz not null default now()
);

grant usage on schema webapps to {webapps_principal};
grant select, insert, update, delete on all tables in schema webapps to {webapps_principal};


-- a walk's table: its latest version, one row per position (python/src/_shared/core/database/walk_rows.py)
-- - one schema per web app, named after its dataset, one table per walk, named after it
-- - read by a load through unity catalog, where the database is registered as the catalog webapps_<environment> (the
--   owner's, databricks/README.md): ingest_lakebase copies a walk's rows into brnz_<dataset>
-- - record_index: the row's place in the draft, 0 for the first, the key. not sent to bronze: the web app checks the
--   draft at Submit and places a failure on its row by it (python/src/_shared/core/warehouse/draft_check.py)
-- - nothing of the walk's own: a load sends every column, as a file's (ingest_lakebase). the day of the walk's last
--   Submit is kept in webapps.settings
-- - then brnz_<dataset>'s columns in its order, reading_status first: create_tables.sql. a column added to bronze is
--   added here too, by an alter table, in the same place
-- - every column text, as in bronze: a type would help only the app's checks, and nothing in the warehouse relies on
--   one. empty text: not filled yet, n.a: not taken (python/src/_shared/core/work_in_progress_row.py)
-- - no saved_at: a save writes only its own row, the last one stays
-- - rows are never deleted: after Submit they are what bronze got, until the walk starts again
-- - a new walk: its table here, the same columns as its web app's others, and its grant below
create schema if not exists journal_entries;

create table if not exists journal_entries.morning (
    record_index text primary key,
    reading_status text,
    date_time text,
    device text,
    room text,
    bench text,
    spot text,
    ml text,
    ec text,
    ph text,
    temperature text,
    remarks text
);

create table if not exists journal_entries.afternoon (like journal_entries.morning including all);

create table if not exists journal_entries.mother (like journal_entries.morning including all);

grant usage on schema journal_entries to {webapps_principal};
grant select, insert, update, delete on all tables in schema journal_entries to {webapps_principal};

create schema if not exists grosens_readings;

create table if not exists grosens_readings.grosens (
    record_index text primary key,
    reading_status text,
    date_time text,
    room text,
    room_side text,
    ec_min text,
    ec_max text,
    wc_min text,
    wc_max text
);

grant usage on schema grosens_readings to {webapps_principal};
grant select, insert, update, delete on all tables in schema grosens_readings to {webapps_principal};
