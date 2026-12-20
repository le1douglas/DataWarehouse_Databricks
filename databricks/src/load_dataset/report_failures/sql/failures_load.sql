-- audit's tests that judged the load as a whole and did not pass: the report's failures_load
-- - audit's tests only, those of stg_<dataset>: publish tests silver and gold with the same load_id
-- - error first, then fail, warn and skipped
select
    ctl_failures__load.test_status,
    ctl_failures__load.test_description
from identifier(:schema_prefix || '_control.ctl_failures__load') as ctl_failures__load
where
    ctl_failures__load.load_id = :load_id
    and ctl_failures__load.model = 'stg_' || ctl_failures__load.dataset
order by
    case ctl_failures__load.test_status
        when 'error' then 1
        when 'fail' then 2
        when 'warn' then 3
        when 'skipped' then 4
    end,
    ctl_failures__load.test_description
