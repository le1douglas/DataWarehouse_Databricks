-- room is a string (dbt_project.yml): dbt would infer 1.30 as a number
-- the whole numbers are cast to int: dbt infers a seed's as bigint, and silver's whole numbers are int
select
    room,
    room_time,
    cast(floor_number as int) as floor_number,
    assigned_stage,
    cast(benches_total as int) as benches_total,
    cast(record_index as int) as record_index
from {{ ref("seed_rooms") }}
