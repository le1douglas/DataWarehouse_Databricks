-- one row per room side per day, skipped ones included, keyed by its business key
-- - silver is already at this grain
-- - a skipped row kept, with its reading_status: skipped on purpose, its values null
-- - local_date only, not date_time: the day is what the readers want
-- - precision reduced: the values to 2 decimals
with
grosens_readings as (select * from {{ ref("slvr_grosens_readings") }}),

assign_values as (
    select
        grosens_readings.row_id,
        grosens_readings.ec_min::decimal(4, 2) as ec_min,
        grosens_readings.ec_max::decimal(4, 2) as ec_max,
        grosens_readings.wc_min::decimal(4, 2) as wc_min,
        grosens_readings.wc_max::decimal(4, 2) as wc_max
    from grosens_readings
)


select
    grosens_readings.row_id,
    grosens_readings.local_date,
    grosens_readings.reading_status,
    grosens_readings.room,
    grosens_readings.room_side,
    assign_values.ec_min,
    assign_values.ec_max,
    assign_values.wc_min,
    assign_values.wc_max

from grosens_readings
left join assign_values using (row_id)
