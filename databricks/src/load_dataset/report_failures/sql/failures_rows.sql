-- audit's failing rows, one per test and row: the report's failures_rows, grouped there per record
-- - audit's tests only, those of stg_<dataset>: publish tests silver and gold with the same load_id
-- - by the record's place in the draft (record_index, null for a file placed by hand), then its row_id, then fail
--   before warn
-- - failing_row and source_row: json objects as text
-- - failing_row: the staging row the test judged. source_row: the row as the file sent it
select
    ctl_failures__rows.row_id,
    ctl_failures__rows.record_index,
    ctl_failures__rows.test_name,
    ctl_failures__rows.test_status,
    ctl_failures__rows.test_description,
    ctl_failures__rows.field,
    ctl_failures__rows.failing_row,
    ctl_failures__rows.source_row
from identifier(:schema_prefix || '_control.ctl_failures__rows') as ctl_failures__rows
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
