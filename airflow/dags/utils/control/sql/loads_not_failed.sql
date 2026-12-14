-- the loads of a file that did not fail, with their current state
select
    ctl_loads__current.load_id,
    ctl_loads__current.state
from dw_control.ctl_loads__current
where
    ctl_loads__current.content_hash = :content_hash
    and ctl_loads__current.state != 'failed'
