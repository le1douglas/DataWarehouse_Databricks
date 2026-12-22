-- the load's state when the run ends: the head of the report
select
    ctl_loads__current.load_id,
    ctl_loads__current.dataset,
    ctl_loads__current.state,
    ctl_loads__current.state_description
from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
where ctl_loads__current.load_id = :load_id
