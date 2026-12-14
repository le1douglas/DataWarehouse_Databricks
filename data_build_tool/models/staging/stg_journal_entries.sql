-- the journal entries, typed. the csv is written by a program of ours, so only this is mapped:
-- - empty to null
-- - remarks trimmed
-- - spot to relative position
-- date_time is taken with the offset the csv sends, such as +01:00: one without fails not_null
-- anything else is an upstream fault and fails a data test
with
    -- the load airflow names only, so every data test judges it alone
    select_load as (
        select *
        from {{ source("dw_bronze", "brnz_journal_entries") }}
        where {{ is_selected_load() }}
    ),

    -- empty means null
    -- - n.a becomes null in cast_select, whatever the type. reading_status says where a null is allowed
    nullify_empty as (
        select
            row_id,
            nullif(date_time, '') as date_time,
            -- measured, unreliable or skipped, decided by the web app and taken as sent: it says which nulls the
            -- data tests allow, see stg_journal_entries.yml
            nullif(reading_status, '') as reading_status,
            nullif(device, '') as device,
            nullif(room, '') as room,
            nullif(bench, '') as bench,
            nullif(spot, '') as spot,
            nullif(ml, '') as ml,
            nullif(ec, '') as ec,
            nullif(ph, '') as ph,
            nullif(temperature, '') as temperature,
            -- free text: trimmed, null only when blank
            nullif(trim(remarks), '') as remarks
        from select_load
    ),

    -- spot to relative position, such as drip_left to front_left_up:
    -- - always front
    -- - drip is up, drain is down
    -- - any other value is null and fails not_null
    map_relative_position as (
        select
            row_id,
            date_time,
            reading_status,
            device,
            room,
            bench,
            case
                when spot rlike r'^(drip|drain)_(left|right)$'
                then
                    'front_'
                    || split_part(spot, '_', 2)
                    || case when split_part(spot, '_', 1) = 'drip' then '_up' else '_down' end
            end as relative_position,
            ml,
            ec,
            ph,
            temperature,
            remarks
        from nullify_empty
    ),

    -- the place, such as 1.30_4_front_left_up:
    -- - null when a part is null, so not_null fails
    -- - a combination that does not exist fails the relationships test, such as a bench the room has not
    -- - room, bench and relative_position are dropped by cast_select, which keeps only the yml's columns
    assign_absolute_position as (
        select
            row_id,
            date_time,
            reading_status,
            device,
            room || '_' || bench || '_' || relative_position as absolute_position,
            ml,
            ec,
            ph,
            temperature,
            remarks
        from map_relative_position
    ),

    -- the day as the source wrote it, such as 2026-12-03 from 2026-12-03T23:30:00-05:00
    -- - from the text, before the cast: a timestamp keeps the instant, not the offset it was sent with
    -- - not date_time's day in the timezone var: the two differ when the source is in another zone
    -- - the first 10 characters: castable takes a date_time only when it starts with an iso date
    -- - a date_time that cannot be cast may still give one: the source wrote that day, and not_null refuses the row
    assign_local_date as (
        select
            assign_absolute_position.row_id,
            assign_absolute_position.date_time,
            left(assign_absolute_position.date_time, 10) as local_date,
            assign_absolute_position.reading_status,
            assign_absolute_position.device,
            assign_absolute_position.absolute_position,
            assign_absolute_position.ml,
            assign_absolute_position.ec,
            assign_absolute_position.ph,
            assign_absolute_position.temperature,
            assign_absolute_position.remarks
        from assign_absolute_position
    )

    {{ cast_select("assign_local_date") }}
