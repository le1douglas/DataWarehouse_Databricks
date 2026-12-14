-- a row for the new state, only when the load's current state is the one before it
-- - dataset, uri and content_hash: copied from the current row (ctl_loads__current)
-- - returns num_affected_rows: 1, or 0 when the load is in another state, or not there
-- - no transaction: one load runs at a time, and only its own run writes its states
insert into dw_control.ctl_loads (load_id, dataset, state, recorded_at, uri, content_hash, state_description)
select
    ctl_loads__current.load_id,
    ctl_loads__current.dataset,
    :state as state,
    current_timestamp() as recorded_at,
    ctl_loads__current.uri,
    ctl_loads__current.content_hash,
    :state_description as state_description
from dw_control.ctl_loads__current
where
    ctl_loads__current.load_id = :load_id
    and ctl_loads__current.state = :previous_state
