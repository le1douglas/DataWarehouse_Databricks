select
    device,
    manufacturer
from {{ ref("seed_devices") }}
