-- one row per test run of a load that did not pass: the columns ctl_failures__rows and ctl_failures__load share
-- - a run belongs to a load through the load_id var the job load_dataset passes to dbt
-- - the load first: its dbt builds, then only their test results, then only their stored rows. a reader's
--   where load_id = … then reaches every table here, so a query reads one load's rows, not every load's
-- - elementary_test_results_id, is_single_row and error_message are internal: to join the stored rows, to split the
--   two views, and for ctl_failures__load
with
dbt_invocations as (select * from {{ ref("elementary", "dbt_invocations") }}),

current_loads as (select * from {{ ref("ctl_loads__current") }}),

elementary_test_results as (select * from {{ ref("elementary", "elementary_test_results") }}),

test_result_rows as (select * from {{ ref("elementary", "test_result_rows") }}),

dbt_tests as (select * from {{ ref("elementary", "dbt_tests") }}),

-- the dbt builds of a load, each by the load_id var it ran with. a setup build or a hand run has none
-- - invocation_vars: the run's vars as a json object, stored as text
find_load_invocations as (
    select
        dbt_invocations.invocation_id,
        current_loads.load_id,
        current_loads.dataset,
        current_loads.state,
        current_loads.uri,
        current_loads.recorded_at,
        current_loads.state_description
    from dbt_invocations
    inner join
        current_loads
        on current_loads.load_id = get_json_object(dbt_invocations.invocation_vars, '$.load_id')
),

-- the test runs of those builds that did not pass
list_load_test_results as (
    select
        find_load_invocations.load_id,
        find_load_invocations.dataset,
        find_load_invocations.state,
        find_load_invocations.uri,
        find_load_invocations.recorded_at,
        find_load_invocations.state_description,
        elementary_test_results.id,
        elementary_test_results.invocation_id,
        elementary_test_results.detected_at,
        elementary_test_results.status,
        elementary_test_results.test_short_name,
        elementary_test_results.test_unique_id,
        elementary_test_results.table_name,
        elementary_test_results.column_name,
        elementary_test_results.test_params,
        elementary_test_results.test_results_description
    from find_load_invocations
    inner join elementary_test_results using (invocation_id)
    where elementary_test_results.status != 'pass'
),

-- what each of those runs stored, in one pass over its rows: whether they carry a row_id (single row: anything else
-- is a failure of the test as a whole), and all of them as a json array as text, in the order elementary stored them.
-- none for an error or a skip
-- - result_row: one returned row as a json object, stored as text
-- - grouped by load_id too, so that the reader's load_id reaches the stored rows
summarize_stored_rows as (
    select
        list_load_test_results.load_id,
        list_load_test_results.id,
        bool_or(map_contains_key(from_json(test_result_rows.result_row, 'map<string,string>'), 'row_id'))
            as is_single_row,
        '['
        || listagg(test_result_rows.result_row, ',') within group (order by test_result_rows.row_index)
        || ']' as test_output_raw
    from list_load_test_results
    inner join test_result_rows on list_load_test_results.id = test_result_rows.elementary_test_results_id
    group by list_load_test_results.load_id, list_load_test_results.id
)

select
    list_load_test_results.id as elementary_test_results_id,
    list_load_test_results.load_id as load_id,
    list_load_test_results.state as load_state,
    list_load_test_results.state_description as load_state_description,
    list_load_test_results.uri as load_uri,
    list_load_test_results.recorded_at as load_recorded_at,
    list_load_test_results.invocation_id as test_invocation_id,
    list_load_test_results.detected_at as test_detected_at,
    list_load_test_results.status as test_status,
    list_load_test_results.test_short_name as test_name,
    -- the message the user sees: the test's meta.description, as the project has it now
    dbt_tests.description as test_description,
    summarize_stored_rows.test_output_raw as test_output_raw,
    list_load_test_results.dataset as dataset,
    list_load_test_results.table_name as model,
    -- the column of a column test, or the columns a model-level test names, joined. null for a test that names none:
    -- a row count, an expression, the business key
    -- - test_params: the test's arguments as a json object, stored as text
    coalesce(
        list_load_test_results.column_name,
        get_json_object(list_load_test_results.test_params, '$.column_A')
        || ', '
        || get_json_object(list_load_test_results.test_params, '$.column_B'),
        -- non_overlapping_dates_in_load_and_silver
        get_json_object(list_load_test_results.test_params, '$.partition_by')
        || ', '
        || get_json_object(list_load_test_results.test_params, '$.start_column')
        || ', '
        || get_json_object(list_load_test_results.test_params, '$.end_column'),
        -- a list: unique_columns_in_load_and_silver, a key test's column_names
        array_join(
            from_json(
                coalesce(
                    get_json_object(list_load_test_results.test_params, '$.columns'),
                    get_json_object(list_load_test_results.test_params, '$.column_names')
                ),
                'array<string>'
            ),
            ', '
        )
    ) as field,
    coalesce(summarize_stored_rows.is_single_row, false) as is_single_row,
    -- why the test could not run: dbt's error, as elementary keeps it. for a fail or warn elementary only repeats the
    -- count ("Got 1 result"), so it is left out
    if(list_load_test_results.status = 'error', list_load_test_results.test_results_description, null)
        as error_message

from list_load_test_results
left join dbt_tests on list_load_test_results.test_unique_id = dbt_tests.unique_id
left join summarize_stored_rows using (load_id, id)
