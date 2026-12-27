-- owned by the pipeline's service principal: postgres lets only the owner alter or drop a table
-- a change to a table that exists is an alter table, written next to its create: if not exists skips it
create schema if not exists webapps;

create table if not exists webapps.settings (
    key text primary key,
    value jsonb not null,
    saved_at timestamptz not null default now()
);

-- not in the draft's table: a load sends every column of it
create table if not exists webapps.drafts_metadata (
    dataset text not null,
    draft text not null,
    last_submitted_on date not null,
    saved_at timestamptz not null default now(),
    primary key (dataset, draft)
);

grant usage on schema webapps to {webapps_principal};
grant select, insert, update, delete on all tables in schema webapps to {webapps_principal};

-- TODO delete once prod runs v2.6.0: its drafts' tables of v2.5.0, with their rows, made again below without day
do $$
declare
    old_table regclass;
begin
    for old_table in
        select attrelid::regclass
        from pg_attribute
        where
            attname = 'day'
            and attrelid in (
                to_regclass('journal_entries.morning'),
                to_regclass('journal_entries.afternoon'),
                to_regclass('journal_entries.mother'),
                to_regclass('grosens_readings.grosens')
            )
    loop
        execute 'drop table ' || old_table;
    end loop;
end
$$;

-- record_index is the draft's key and never reaches bronze. then brnz_<dataset>'s columns in its order: a column
-- added to bronze is added here too, by an alter table
-- every column text, as in bronze: nothing in the warehouse relies on a type
-- a new draft: its table here and its grant below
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
