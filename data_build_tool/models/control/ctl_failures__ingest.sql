-- one row per file ingest refused (databricks/src/load_dataset/ingest/): a bad name, no file, a duplicate, a row with
-- the wrong number of fields, a header that does not match bronze
-- - no dbt build saw it, so not on ctl_failures: the reason is in ctl_loads, written by ingest
-- - the load columns have the names they have in ctl_failures__rows and ctl_failures__load
with
loads as (select * from {{ source("control", "ctl_loads") }})

select
    loads.load_id as load_id,
    loads.state as load_state,
    loads.state_description as load_state_description,
    loads.uri as load_uri,
    loads.recorded_at as load_recorded_at,
    loads.dataset as dataset

from loads
-- the load's only row: no state follows it
where loads.state = 'refused_at_ingest'

-- newest load first, its rows together
order by load_recorded_at desc, load_id
