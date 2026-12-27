select
    device,
    manufacturer
from {{ ref("ref_devices") }}
