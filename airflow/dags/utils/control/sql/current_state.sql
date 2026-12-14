-- the load's current state: no row when the load is not there
select ctl_loads__current.state
from dw_control.ctl_loads__current
where ctl_loads__current.load_id = :load_id
