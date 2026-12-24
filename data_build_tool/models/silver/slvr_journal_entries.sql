-- the newest load wins, even an old file sent again
select * from {{ ref("stg_journal_entries") }}  -- noqa: AM04
