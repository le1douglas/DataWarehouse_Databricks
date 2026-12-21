-- the loads of the same content that did not fail, with their current state
-- - not a delivery ingest refused: none of its rows reached bronze, so it can be sent again, to the right dataset too
select
    ctl_loads__current.load_id,
    ctl_loads__current.state
from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
where
    ctl_loads__current.content_hash = :content_hash
    and ctl_loads__current.state not in ('failed', 'refused_at_ingest')
