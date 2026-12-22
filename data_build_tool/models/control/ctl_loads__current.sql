-- one row per load, its latest row in ctl_loads: its current state
-- - ctl_loads is append only, one row per state
-- - read by the job load_dataset (databricks/src/load_dataset/) and by ctl_failures
with
loads as (select * from {{ source("control", "ctl_loads") }})

select
    loads.load_id as load_id,
    loads.dataset as dataset,
    loads.state as state,
    loads.state_description as state_description,
    loads.uri as uri,
    loads.content_hash as content_hash,
    loads.recorded_at as recorded_at

from loads
-- the latest row of each load
-- - its states are written one after another, yet two may share a recorded_at: current_timestamp() is fixed for a
--   statement, and record_outcome writes two in one run. then the later state in the order a load goes through wins
qualify row_number() over (
    partition by loads.load_id
    order by
        loads.recorded_at desc,
        case loads.state
            when 'landed' then 1
            when 'refused_at_ingest' then 1
            when 'accepted' then 2
            when 'refused' then 2
            when 'published' then 3
            when 'failed' then 3
        end desc
) = 1
