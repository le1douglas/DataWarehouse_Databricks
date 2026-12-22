-- a load's state when its run ended, in words: what a page says of it
-- - the views without a schema: the caller names it, control's (databricks_api.query). :load_id: the run's id
-- - no row: ingest broke before it recorded the load
select
    ctl_loads__current.state,
    ctl_loads__current.state_description
from ctl_loads__current
where ctl_loads__current.load_id = :load_id
