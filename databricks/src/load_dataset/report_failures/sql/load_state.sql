-- the load's state when the run ends: the head of the report
-- - recorded_at as text with its offset, 2026-12-19T22:42:56.837889+00:00: spark gives python a time without its zone
select
    ctl_loads__current.load_id,
    ctl_loads__current.dataset,
    ctl_loads__current.state,
    ctl_loads__current.state_description,
    date_format(ctl_loads__current.recorded_at, "yyyy-MM-dd'T'HH:mm:ss.SSSSSSxxx") as recorded_at
from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
where ctl_loads__current.load_id = :load_id
