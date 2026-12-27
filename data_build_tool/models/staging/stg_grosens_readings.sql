-- the csv is ours: anything not mapped here is an upstream fault and fails a data test
with
select_load as (
    {{ select_staging_input(source("bronze", "brnz_grosens_readings")) }}
),

-- n.a becomes null later, in cast_select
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

-- local_date from the text, before the cast: a timestamp keeps the instant, not the offset it was sent with
-- a date_time that cannot be cast may still give one: date_time's not_null refuses the row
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
