-- a day without readings is a row too, so a missing reading shows
-- max(), not any_value(): on databricks it keeps nulls, and the pivot's case makes every other position's row null
with

journal_entries as (
    select * from {{ ref("fct_journal_entries") }}
),

grosens_readings as (
    select * from {{ ref("fct_grosens_readings") }}
),

dim_absolute_positions as (
    select * from {{ ref("dim_absolute_positions") }}
),

dim_plants_batches as (
    select * from {{ ref("dim_plants_batches") }}
),

dim_rooms as (
    select * from {{ ref("dim_rooms") }}
    where
        assigned_stage = 'flowering'
),

-- grosens readings too: a day with only those has its row
union_local_dates as (
    {{ dbt_utils.union_relations(
        relations=[ref("fct_journal_entries"), ref("fct_grosens_readings")],
        include=["local_date"],
        source_column_name=none
    ) }}
),

find_date_ranges as (
    select
        min(union_local_dates.local_date) as first_date,
        -- today in the timezone var: the session's day is utc's
        greatest(
            max(union_local_dates.local_date),
            cast(convert_timezone('{{ var("timezone") }}', current_timestamp()) as date)
        ) as latest_date
    from union_local_dates
),

-- from the date itself: date_trunc gives a timestamp, whose day is utc's
extend_to_sunday as (
    select
        find_date_ranges.first_date,
        date_add(
            find_date_ranges.latest_date, 7 - extract(dayofweek_iso from find_date_ranges.latest_date)
        ) as last_date
    from find_date_ranges
),

spine_date_room as (
    select
        dim_rooms.room,
        days.local_date
    from dim_rooms
    cross join extend_to_sunday
    -- no rows when no dataset has any: the dates are null
    cross join lateral explode(sequence(extend_to_sunday.first_date, extend_to_sunday.last_date, interval 1 day))
        as days (local_date)
),

assign_position as (
    select
        journal_entries.row_id,
        dim_absolute_positions.room,
        journal_entries.local_date,
        dim_absolute_positions.horizontal,
        case dim_absolute_positions.vertical
            when 'up' then 'drip'
            when 'down' then 'drain'
        end as vertical
    from journal_entries
    left join dim_absolute_positions using (absolute_position)
),

{% set horizontals = ["left", "right"] %}
{% set verticals = ["drip", "drain"] %}
{% set measures = ["ph", "ec", "ml", "remarks", "reading_status"] %}
{% set grosens_values = ["ec_min", "ec_max", "wc_min", "wc_max"] %}

spine_date_room_position as (
    select
        spine_date_room.room,
        spine_date_room.local_date,
        horizontals.horizontal,
        verticals.vertical
    from spine_date_room
    cross join explode(array('{{ horizontals | join("', '") }}')) as horizontals (horizontal)
    cross join explode(array('{{ verticals | join("', '") }}')) as verticals (vertical)
),

assign_readings as (
    select
        spine_date_room_position.room,
        spine_date_room_position.local_date,
        spine_date_room_position.horizontal,
        spine_date_room_position.vertical,
        journal_entries.ph,
        journal_entries.ec,
        journal_entries.ml,
        journal_entries.remarks,
        coalesce(journal_entries.reading_status, 'missing') as reading_status
    from spine_date_room_position
    -- assign_position finds the row_id of the journal entry: sqlfluff counts no join by using as a reference
    left join assign_position using (room, local_date, horizontal, vertical)  -- noqa: ST11
    left join journal_entries using (row_id)
),

-- drip_ph, ..., drain_reading_status
pivot_drip_drain as (
    select
        assign_readings.room,
        assign_readings.local_date,
        assign_readings.horizontal,
    {% for measure in measures %}
        {{ dbt_utils.pivot(
            "assign_readings.vertical",
            verticals,
            agg="max",
            then_value="assign_readings." ~ measure,
            else_value="null",
            suffix="_" ~ measure,
            quote_identifiers=False
        ) }}{{ "," if not loop.last }}
    {% endfor %}
    from assign_readings
    group by assign_readings.room, assign_readings.local_date, assign_readings.horizontal
),

-- left_drip_ph, ..., right_drain_reading_status
pivot_left_right as (
    select
        pivot_drip_drain.room,
        pivot_drip_drain.local_date,
    {% for vertical in verticals %}
    {% for measure in measures %}
        {{ dbt_utils.pivot(
            "pivot_drip_drain.horizontal",
            horizontals,
            agg="max",
            then_value="pivot_drip_drain." ~ vertical ~ "_" ~ measure,
            else_value="null",
            suffix="_" ~ vertical ~ "_" ~ measure,
            quote_identifiers=False
        ) }}{{ "," if not loop.last }}
    {% endfor %}{{ "," if not loop.last }}
    {% endfor %}
    from pivot_drip_drain
    group by pivot_drip_drain.room, pivot_drip_drain.local_date
),

-- left_grosens_ec_min, ..., right_grosens_wc_max
pivot_grosens as (
    select
        grosens_readings.room,
        grosens_readings.local_date,
    {% for grosens_value in grosens_values %}
        {{ dbt_utils.pivot(
            "grosens_readings.room_side",
            horizontals,
            agg="max",
            then_value="grosens_readings." ~ grosens_value,
            else_value="null",
            suffix="_grosens_" ~ grosens_value,
            quote_identifiers=False
        ) }}{{ "," if not loop.last }}
    {% endfor %}
    from grosens_readings
    group by grosens_readings.room, grosens_readings.local_date
),

-- at most one: staging refuses flowering dates that overlap in a room
assign_plants_batch as (
    select
        spine_date_room.room,
        spine_date_room.local_date,
        dim_plants_batches.pp_number,
        dim_plants_batches.strain
    from spine_date_room
    left join dim_plants_batches
        on
            spine_date_room.room = dim_plants_batches.room
            and spine_date_room.local_date
            between dim_plants_batches.date_flower_start and dim_plants_batches.date_flower_end
),

generate_iso_dates as (
    select
        spine_date_room.room,
        spine_date_room.local_date,
        extract(yearofweek from spine_date_room.local_date) as iso_year,
        extract(week from spine_date_room.local_date) as iso_week
    from spine_date_room
),

-- drain_ml is measured on 3 plants
generate_drain_ml_per_plant as (
    select
        pivot_left_right.room,
        pivot_left_right.local_date,
    {% for horizontal in horizontals %}
        round(pivot_left_right.{{ horizontal }}_drain_ml / 3.0)::int
            as {{ horizontal }}_drain_ml_per_plant{{ "," if not loop.last }}
    {% endfor %}
    from pivot_left_right
),

-- decimal(12, 3): any two int ml fit. decimal(5, 3) overflowed on a typo
-- TODO staging refuses implausible ml, then back to decimal(5, 3) (docs/REMINDERS.md)
generate_drain_percentage as (
    select
        pivot_left_right.room,
        pivot_left_right.local_date,
    {% for horizontal in horizontals %}
        round(
            generate_drain_ml_per_plant.{{ horizontal }}_drain_ml_per_plant::decimal(10, 0)
            / nullif(pivot_left_right.{{ horizontal }}_drip_ml, 0),
            3
        )::decimal(12, 3)
        as {{ horizontal }}_drain_percentage{{ "," if not loop.last }}
    {% endfor %}
    from pivot_left_right
    left join generate_drain_ml_per_plant using (room, local_date)
),

final as (
    select
        spine_date_room.room,
        dim_rooms.room_time,
        assign_plants_batch.strain,
        assign_plants_batch.pp_number,
        spine_date_room.local_date,
        generate_iso_dates.iso_year,
        generate_iso_dates.iso_week,
        pivot_grosens.left_grosens_ec_min,
        pivot_grosens.left_grosens_ec_max,
        pivot_grosens.left_grosens_wc_min,
        pivot_grosens.left_grosens_wc_max,
        pivot_left_right.left_drip_ph,
        pivot_left_right.left_drip_ec,
        pivot_left_right.left_drip_ml,
        pivot_left_right.left_drip_remarks,
        pivot_left_right.left_drip_reading_status,
        pivot_left_right.left_drain_ph,
        pivot_left_right.left_drain_ec,
        pivot_left_right.left_drain_ml,
        pivot_left_right.left_drain_remarks,
        pivot_left_right.left_drain_reading_status,
        generate_drain_ml_per_plant.left_drain_ml_per_plant,
        generate_drain_percentage.left_drain_percentage,
        pivot_grosens.right_grosens_ec_min,
        pivot_grosens.right_grosens_ec_max,
        pivot_grosens.right_grosens_wc_min,
        pivot_grosens.right_grosens_wc_max,
        pivot_left_right.right_drip_ph,
        pivot_left_right.right_drip_ec,
        pivot_left_right.right_drip_ml,
        pivot_left_right.right_drip_remarks,
        pivot_left_right.right_drip_reading_status,
        pivot_left_right.right_drain_ph,
        pivot_left_right.right_drain_ec,
        pivot_left_right.right_drain_ml,
        pivot_left_right.right_drain_remarks,
        pivot_left_right.right_drain_reading_status,
        generate_drain_ml_per_plant.right_drain_ml_per_plant,
        generate_drain_percentage.right_drain_percentage
    from spine_date_room
    left join dim_rooms using (room)
    left join assign_plants_batch using (room, local_date)
    left join pivot_left_right using (room, local_date)
    left join pivot_grosens using (room, local_date)
    left join generate_iso_dates using (room, local_date)
    left join generate_drain_ml_per_plant using (room, local_date)
    left join generate_drain_percentage using (room, local_date)
)

select * from final
