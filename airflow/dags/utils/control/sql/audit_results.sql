-- what audit's tests found in the load, as ctl_failures__rows and ctl_failures__load show them
-- - audit's tests are those of stg_<dataset>. publish runs with the same load_id, on silver and gold
-- - warnings: the tests that warned, each once
-- - tests and failing_rows: the failing rows, a test by its name and field
-- - file_failures: a test of the load as a whole that did not pass, or could not run
-- - replaced_rows: the load's rows that replace a silver row with the same unique_key, by warn_overwritten_rows
with
audit_rows as (
    select
        ctl_failures__rows.test_name,
        ctl_failures__rows.field,
        ctl_failures__rows.row_id,
        ctl_failures__rows.test_status
    from dw_control.ctl_failures__rows
    where
        ctl_failures__rows.load_id = :load_id
        and ctl_failures__rows.model = 'stg_' || ctl_failures__rows.dataset
),

audit_load as (
    select
        ctl_failures__load.test_name,
        ctl_failures__load.field,
        ctl_failures__load.test_status
    from dw_control.ctl_failures__load
    where
        ctl_failures__load.load_id = :load_id
        and ctl_failures__load.model = 'stg_' || ctl_failures__load.dataset
),

warned_tests as (
    select
        audit_rows.test_name,
        audit_rows.field
    from audit_rows
    where audit_rows.test_status = 'warn'
    union
    select
        audit_load.test_name,
        audit_load.field
    from audit_load
    where audit_load.test_status = 'warn'
),

count_warnings as (
    select count(*) as warnings
    from warned_tests
),

count_failing_rows as (
    select
        -- a struct, so a test without a field counts too: count(distinct a, b) skips a null
        count(distinct struct(audit_rows.test_name, audit_rows.field)) as tests,
        count(distinct audit_rows.row_id) as failing_rows
    from audit_rows
    where audit_rows.test_status = 'fail'
),

count_file_failures as (
    select count(*) as file_failures
    from audit_load
    where audit_load.test_status != 'warn'
),

count_replaced_rows as (
    select count(distinct audit_rows.row_id) as replaced_rows
    from audit_rows
    where audit_rows.test_name = 'warn_overwritten_rows'
)

select
    count_warnings.warnings,
    count_failing_rows.tests,
    count_failing_rows.failing_rows,
    count_file_failures.file_failures,
    count_replaced_rows.replaced_rows
from count_warnings
cross join count_failing_rows
cross join count_file_failures
cross join count_replaced_rows
