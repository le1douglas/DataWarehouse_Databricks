-- one row per test run that judged the load as a whole and did not pass: a file failure such as the row count, an
-- error, a skip
-- - only the runs whose stored rows carry no row_id (not is_single_row): ctl_failures__rows has the others
-- - an error or a skip is the test failing, not the data, but the load could not be judged: it is refused all the
--   same
-- - a file ingest refused never reached dbt: ctl_failures__ingest
with
failures as (select * from {{ ref("ctl_failures") }})

select
    failures.load_id as load_id,
    failures.load_state as load_state,
    failures.load_state_description as load_state_description,
    failures.load_uri as load_uri,
    failures.load_recorded_at as load_recorded_at,
    failures.test_invocation_id as test_invocation_id,
    failures.test_detected_at as test_detected_at,
    failures.test_status as test_status,
    failures.test_name as test_name,
    failures.test_description as test_description,
    failures.test_output_raw as test_output_raw,
    failures.dataset as dataset,
    failures.model as model,
    failures.field as field,
    failures.error_message as error_message

from failures
where not failures.is_single_row

-- newest load first, its rows together
order by load_recorded_at desc, load_id
