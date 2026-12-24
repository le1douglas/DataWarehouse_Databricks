-- the csv is ours: anything not mapped here is an upstream fault and fails a data test
with
select_load as (
    {{ select_staging_input(source("bronze", "brnz_journal_entries")) }}
),

-- n.a becomes null later, in cast_select
nullify_empty as (
    select
        row_id,
        nullif(date_time, '') as date_time,
        nullif(reading_status, '') as reading_status,
        nullif(device, '') as device,
        nullif(room, '') as room,
        nullif(bench, '') as bench,
        nullif(spot, '') as spot,
        nullif(ml, '') as ml,
        nullif(ec, '') as ec,
        nullif(ph, '') as ph,
        nullif(temperature, '') as temperature,
        nullif(trim(remarks), '') as remarks
    from select_load
),

-- always front, drip up and drain down: any other spot is null and fails not_null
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

-- room, bench and relative_position are dropped by cast_select, which keeps only the yml's columns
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

-- local_date from the text, before the cast: a timestamp keeps the instant, not the offset it was sent with
-- a date_time that cannot be cast may still give one: date_time's not_null refuses the row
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
