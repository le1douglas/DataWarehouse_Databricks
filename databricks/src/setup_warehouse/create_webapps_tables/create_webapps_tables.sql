-- the web apps' tables, in their own database (lakebase's postgres), and what their app may do with them
-- - run by webapps_tables.py as the pipeline's service principal, which owns them: postgres lets only the owner
--   alter or drop a table. the app reads and writes rows
-- - safe to run again: if not exists throughout, and a grant given again changes nothing. an app made again has a new
--   service principal, which gets its grants here
-- - a change to a table that exists is an alter table, written here next to the create: if not exists skips it
-- - {webapps_principal}: the application id of the app's service principal, its role's name, filled in by the script
create schema if not exists webapps;

-- the settings a person changes while the app runs, such as in a settings dialog
-- (python/src/_shared/core/database/persistent_setting.py): one row per setting that was set
create table if not exists webapps.settings (
    key text primary key,
    value jsonb not null,
    saved_at timestamptz not null default now()
);

-- what the web apps keep of each draft besides its rows: the day of its last Submit whose load started
-- (python/src/_shared/core/database/draft_rows.py)
-- - dataset and draft: the draft's table, <dataset>.<draft>, such as journal_entries.morning
-- - one row per draft that was sent since it started, deleted as the draft starts again
-- - not in the draft's table: a load sends every column of it (ingest_lakebase)
create table if not exists webapps.drafts_metadata (
    dataset text not null,
    draft text not null,
    last_submitted_on date not null,
    saved_at timestamptz not null default now(),
    primary key (dataset, draft)
);

-- the day of a draft's last Submit was kept in webapps.settings, as the key <dataset>.<draft>.last_submitted_on and
-- the day as json text: moved here, so a draft sent before the move keeps its last Submit. nothing to move once done
insert into webapps.drafts_metadata (dataset, draft, last_submitted_on)
select split_part(key, '.', 1), split_part(key, '.', 2), trim(both '"' from value::text)::date
from webapps.settings
where split_part(key, '.', 3) = 'last_submitted_on'
on conflict (dataset, draft) do nothing;

delete from webapps.settings where split_part(key, '.', 3) = 'last_submitted_on';

grant usage on schema webapps to {webapps_principal};
grant select, insert, update, delete on all tables in schema webapps to {webapps_principal};


-- a draft's table: its latest version, one row per position (python/src/_shared/core/database/draft_rows.py)
-- - one schema per web app, named after its dataset, one table per draft, named after it
-- - read by a load through unity catalog, where the database is registered as the catalog webapps_<environment> (the
--   owner's, databricks/README.md): ingest_lakebase copies a draft's rows into brnz_<dataset>
-- - record_index: the row's place in the draft, 0 for the first, the key. not sent to bronze: the web app checks the
--   draft at Submit and places a failure on its row by it (python/src/_shared/core/warehouse/draft_check.py)
-- - nothing of the draft's own: a load sends every column, as a file's (ingest_lakebase). the day of the draft's last
--   Submit is kept in webapps.drafts_metadata
-- - then brnz_<dataset>'s columns in its order, reading_status first: create_tables.sql. a column added to bronze is
--   added here too, by an alter table, in the same place
-- - every column text, as in bronze: a type would help only the app's checks, and nothing in the warehouse relies on
--   one. empty text: not filled yet, n.a: not taken (python/src/_shared/core/draft_row.py)
-- - no saved_at: a save writes only its own row, the last one stays
-- - rows are never deleted: after Submit they are what bronze got, until the draft starts again
-- - a new draft: its table here, the same columns as its web app's others, and its grant below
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
