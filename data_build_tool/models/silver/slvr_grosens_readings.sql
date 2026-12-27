-- the newest load wins, even an old file sent again
select * from {{ ref("stg_grosens_readings") }}  -- noqa: AM04
