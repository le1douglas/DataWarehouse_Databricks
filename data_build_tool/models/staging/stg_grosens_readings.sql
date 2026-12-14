-- the GroSens readings, typed. the csv is written by a program of ours, the grosens_readings web app, so only this
-- is mapped:
-- - empty to null: a value the user did not type, or a room side skipped
-- date_time is taken with the offset the csv sends, such as +01:00: one without fails not_null
-- anything else is an upstream fault and fails a data test
with
    -- the load airflow names only, so every data test judges it alone
    select_load as (
        select *
        from {{ source("dw_bronze", "brnz_grosens_readings") }}
        where {{ is_selected_load() }}
    ),

    -- empty means null
    -- - n.a becomes null in cast_select: Submit writes it in every value left empty
    nullify_empty as (
        select
            row_id,
            nullif(reading_status, '') as reading_status,
            nullif(date_time, '') as date_time,
            nullif(room, '') as room,
            nullif(room_side, '') as room_side,
            nullif(ec_min, '') as ec_min,
            nullif(ec_max, '') as ec_max,
            nullif(wc_min, '') as wc_min,
            nullif(wc_max, '') as wc_max
        from select_load
    ),

    -- the day as the source wrote it, such as 2026-12-09 from 2026-12-09T14:05:12+01:00: the day of the readings
    -- - from the text, before the cast: a timestamp keeps the instant, not the offset it was sent with
    -- - not date_time's day in the timezone var: the two differ when the source is in another zone
    -- - the first 10 characters: castable takes a date_time only when it starts with an iso date
    -- - a date_time that cannot be cast may still give one: the source wrote that day, and not_null refuses the row
    assign_local_date as (
        select
            nullify_empty.row_id,
            nullify_empty.reading_status,
            nullify_empty.date_time,
            left(nullify_empty.date_time, 10) as local_date,
            nullify_empty.room,
            nullify_empty.room_side,
            nullify_empty.ec_min,
            nullify_empty.ec_max,
            nullify_empty.wc_min,
            nullify_empty.wc_max
        from nullify_empty
    )

    {{ cast_select("assign_local_date") }}
