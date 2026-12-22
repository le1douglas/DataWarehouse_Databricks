select
    room,
    room_time,
    floor_number,
    assigned_stage,
    benches_total,
    record_index
from {{ ref("seed_rooms") }}
