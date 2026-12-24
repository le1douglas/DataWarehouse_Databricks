with
list_benches as (
    select
        room,
        explode(sequence(1, benches_total)) as bench
    from {{ ref("ref_rooms") }}
),

combine_relative_positions as (
    select
        list_benches.room,
        list_benches.bench,
        relative_positions.relative_position
    from list_benches
    cross join {{ ref("ref_relative_positions") }} as relative_positions
)

select
    room || '_' || bench || '_' || relative_position as absolute_position,
    room,
    bench,
    relative_position
from combine_relative_positions
