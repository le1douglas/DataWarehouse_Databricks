-- the web apps' tables, in their own database (lakebase's postgres), and what their app may do with them
-- - run by webapps_tables.py as the pipeline's service principal, which owns them: postgres lets only the owner
--   alter or drop a table. the app reads and writes rows
-- - safe to run again: if not exists throughout, and a grant given again changes nothing. an app made again has a new
--   service principal, which gets its grants here
-- - a change to a table that exists is an alter table, written here next to the create: if not exists skips it
-- - {webapps_principal}: the application id of the app's service principal, its role's name, filled in by the script
create schema if not exists webapps;

-- a web app's unfinished work, one row per draft, its csv as it is (python/src/_shared/core/work_in_progress_csv.py)
create table if not exists webapps.drafts (
    dataset text not null,
    name text not null,
    content text not null,
    saved_at timestamptz not null default now(),
    primary key (dataset, name)
);

-- the settings a person changes while the app runs (python/src/_shared/persistent_setting.py)
create table if not exists webapps.settings (
    key text primary key,
    value jsonb not null,
    saved_at timestamptz not null default now()
);

grant usage on schema webapps to {webapps_principal};
grant select, insert, update, delete on all tables in schema webapps to {webapps_principal};
