-- staging's rows, unchanged: staging holds only the load the job names (select_staging_input), empty without one
-- - a row replaces the one with the same unique_key: the newest load wins, even an old file sent again
-- - select *: the columns are declared only in stg_grosens_readings.yml
select * from {{ ref("stg_grosens_readings") }}  -- noqa: AM04
