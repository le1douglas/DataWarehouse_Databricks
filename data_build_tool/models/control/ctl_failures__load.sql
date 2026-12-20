-- one row per test run that judged the load as a whole and did not pass: a file failure such as the row count, an
-- error, a skip
-- - only the runs whose stored rows carry no row_id (not is_single_row): ctl_failures__rows has the others
-- - an error or a skip is the test failing, not the data, but the load could not be judged: it is refused all the
--   same
-- - a file ingest refused never reached dbt: ctl_failures__ingest
with
failures as (select * from {{ ref("ctl_failures") }}),

elementary_test_results as (select * from {{ ref("elementary", "elementary_test_results") }}),

-- why the test could not run: dbt's error, as elementary keeps it
-- - for a fail or warn elementary only repeats the count ("Got 1 result"), so it is left out
assign_error_message as (
    select
        failures.elementary_test_results_id,
        elementary_test_results.test_results_description as error_message
    from failures
    inner join elementary_test_results on failures.elementary_test_results_id = elementary_test_results.id
    where failures.test_status = 'error'
)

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
    assign_error_message.error_message as error_message

from failures
left join assign_error_message using (elementary_test_results_id)
where not failures.is_single_row

-- newest load first, its rows together
order by load_recorded_at desc, load_id
