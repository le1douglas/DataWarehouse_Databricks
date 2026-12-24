select
    relative_position,
    depth,
    horizontal,
    vertical
from {{ ref("ref_relative_positions") }}
