-- the growers' daily sheet: one row per flowering room per day, from the first day of any dataset to the end of the
-- current week
-- - a day without readings is a row too, so a missing reading shows
-- - four positions per room: left and right, up is the drip of one plant, down the drain of 3
-- - bench and depth never change, so they are left out
-- - silver holds one reading per position per local day (its key), so max() takes the only one
--   - not any_value(): on databricks it keeps nulls, and every other position's row is null in the pivot's case
-- - each cte returns room, local_date and only its own columns; final joins them onto the spine
-- - pivoted with dbt_utils.pivot: journal entries drip and drain first, then side; grosens readings by side
with


-- IMPORTS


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






-- SPINE

-- the days of every dataset the sheet shows, so a day of grosens readings alone has its row too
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
        -- today or the last date of any dataset, whichever is later
        -- - today in the timezone var: no reading tells the day at the source. the session's own day is utc's
        greatest(
            max(union_local_dates.local_date),
            cast(convert_timezone('{{ var("timezone") }}', current_timestamp()) as date)
        ) as latest_date
    from union_local_dates
),

-- to the sunday of the latest date's iso week, so the rest of the week shows as empty rows, ready to fill
-- - from the iso day of the week (monday 1, sunday 7), on the date itself: date_trunc gives a timestamp, whose day
--   is utc's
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






-- PREPARE journal_entries


-- maps up and down to drip and drain, more business useful terms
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







-- PIVOT


{% set horizontals = ["left", "right"] %}
{% set verticals = ["drip", "drain"] %}
-- the measures of a journal entry, pivoted
{% set measures = ["ph", "ec", "ml", "remarks", "reading_status"] %}
-- the values of a grosens reading, pivoted
{% set grosens_values = ["ec_min", "ec_max", "wc_min", "wc_max"] %}


-- every side, drip and drain of each room on each day, so a day without readings gets its defaults too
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


-- the reading of each side, drip and drain, and its default when there is none
-- - reading_status missing: no reading. the other measures stay null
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


-- one row per room, day and side: drip_ph, ..., drain_reading_status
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


-- one row per room and day: left_drip_ph, ..., right_drain_reading_status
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


-- one row per room and day with a grosens reading: left_grosens_ec_min, ..., right_grosens_wc_max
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


-- ADD DIMENSIONS

-- the batch flowering in each room on each day, from its dates, so a day without readings has it too
-- - a day has at most one: staging refuses flowering dates that overlap another batch's in the room
--   (non_overlapping_dates_in_load_and_silver)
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





-- ADD DERIVED COLUMNS


-- useful for filtering
generate_iso_dates as (
    select
        spine_date_room.room,
        spine_date_room.local_date,
        extract(yearofweek from spine_date_room.local_date) as iso_year,
        extract(week from spine_date_room.local_date) as iso_week
    from spine_date_room
),



-- the normal drain_ml is the measurement of 3 plants. Get the value for 1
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



-- ratio between a single plant drip_ml and a single plant drain_ml
-- - decimal(12, 3): any two integer ml fit, up to 2^31 / 3 / 1, 9 digits. was decimal(5, 3), which a typo overflowed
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
