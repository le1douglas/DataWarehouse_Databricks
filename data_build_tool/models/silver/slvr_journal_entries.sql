-- staging's rows, unchanged: staging holds only the load the job names (select_staging_input), empty without one
-- - a row replaces the one with the same unique_key: the newest load wins, even an old file sent again
-- - select *: the columns are declared only in stg_journal_entries.yml
select * from {{ ref("stg_journal_entries") }}  -- noqa: AM04
