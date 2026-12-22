-- audit's failing rows of a load, one per test and row: what the grid highlights
-- - the views without a schema: the caller names it, control's (databricks_api.query). :load_id: the run's id
-- - audit's tests only, those of stg_<dataset>: publish tests silver and gold with the same load_id
-- - by the row's place in the walk, then fail before warn: a view keeps no order
-- - failing_row: the staging row the test judged. field_sources: each column field names → the walk's columns it is
--   made from → the text the walk sent. both json objects as text
select
    ctl_failures__rows.record_index,
    ctl_failures__rows.test_status,
    ctl_failures__rows.test_description,
    ctl_failures__rows.field,
    ctl_failures__rows.field_sources,
    ctl_failures__rows.failing_row
from ctl_failures__rows
where
    ctl_failures__rows.load_id = :load_id
    and ctl_failures__rows.model = 'stg_' || ctl_failures__rows.dataset
order by
    ctl_failures__rows.record_index,
    ctl_failures__rows.row_id,
    case ctl_failures__rows.test_status
        when 'fail' then 1
        when 'warn' then 2
    end,
    ctl_failures__rows.test_description
