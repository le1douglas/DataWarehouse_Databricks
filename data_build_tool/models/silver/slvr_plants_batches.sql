-- the newest load wins, even an old file sent again
select * from {{ ref("stg_plants_batches") }}  -- noqa: AM04
