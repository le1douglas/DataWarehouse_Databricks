with
loads as (select * from {{ source("control", "ctl_loads") }})

select
    loads.load_id as load_id,
    loads.dataset as dataset,
    -- TODO rename state, an sql keyword
    loads.state as state,  -- noqa: RF04
    loads.uri as uri,
    loads.content_hash as content_hash,
    loads.recorded_at as recorded_at

from loads
-- two states may share a recorded_at, as current_timestamp() is fixed per statement: the later in a load's order wins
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
