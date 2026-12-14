-- the load's state when the run ends: the head of report_failures' json
select
    ctl_loads__current.load_id,
    ctl_loads__current.dataset,
    ctl_loads__current.state,
    ctl_loads__current.state_description,
    ctl_loads__current.recorded_at
from dw_control.ctl_loads__current
where ctl_loads__current.load_id = :load_id
