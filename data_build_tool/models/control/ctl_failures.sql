-- one row per test run of a load that did not pass: the columns ctl_failures__rows and ctl_failures__load share
-- - a run belongs to a load through the load_id var the job load_dataset passes to dbt
-- - elementary_test_results_id and is_single_row are internal: to join the stored rows, and to split the two views
with
elementary_test_results as (select * from {{ ref("elementary", "elementary_test_results") }}),

test_result_rows as (select * from {{ ref("elementary", "test_result_rows") }}),

dbt_invocations as (select * from {{ ref("elementary", "dbt_invocations") }}),

dbt_tests as (select * from {{ ref("elementary", "dbt_tests") }}),

current_loads as (select * from {{ ref("ctl_loads__current") }}),

-- the load of the run. a load_id var that is not a uuid matches nothing
-- - invocation_vars: the run's vars as a json object, stored as text
assign_load as (
    select
        elementary_test_results.id,
        current_loads.load_id,
        current_loads.dataset,
        current_loads.state,
        current_loads.uri,
        current_loads.recorded_at,
        current_loads.state_description
    from elementary_test_results
    inner join dbt_invocations using (invocation_id)
    inner join
        current_loads
        on current_loads.load_id = get_json_object(dbt_invocations.invocation_vars, '$.load_id')
),

-- the message the user sees: the test's meta.description, as the project has it now
assign_description as (
    select
        elementary_test_results.id,
        dbt_tests.description
    from elementary_test_results
    inner join dbt_tests on elementary_test_results.test_unique_id = dbt_tests.unique_id
),

-- the columns a model-level test names in a list (unique_columns_in_load_and_silver, a key test's column_names),
-- joined
-- - test_params: the test's arguments as a json object, stored as text
list_test_columns as (
    select
        elementary_test_results.id,
        array_join(
            from_json(
                coalesce(
                    get_json_object(elementary_test_results.test_params, '$.columns'),
                    get_json_object(elementary_test_results.test_params, '$.column_names')
                ),
                'array<string>'
            ),
            ', '
        ) as test_columns
    from elementary_test_results
),

-- the column of a column test, or the columns a model-level test names, joined
-- - null for a test that names none: a row count, an expression, the business key
assign_field as (
    select
        elementary_test_results.id,
        coalesce(
            elementary_test_results.column_name,
            get_json_object(elementary_test_results.test_params, '$.column_A')
            || ', '
            || get_json_object(elementary_test_results.test_params, '$.column_B'),
            -- non_overlapping_dates_in_load_and_silver
            get_json_object(elementary_test_results.test_params, '$.partition_by')
            || ', '
            || get_json_object(elementary_test_results.test_params, '$.start_column')
            || ', '
            || get_json_object(elementary_test_results.test_params, '$.end_column'),
            list_test_columns.test_columns
        ) as field
    from elementary_test_results
    left join list_test_columns using (id)
),

-- single row: the run stored rows that carry a row_id. anything else is a failure of the test as a whole
-- - result_row: one returned row as a json object, stored as text
assign_is_single_row as (
    select
        test_result_rows.elementary_test_results_id as id,
        bool_or(map_contains_key(from_json(test_result_rows.result_row, 'map<string,string>'), 'row_id'))
            as is_single_row
    from test_result_rows
    group by 1
),

-- everything the run returned, a json array as text, in the order elementary stored it. none for an error or a skip
collect_test_output as (
    select
        test_result_rows.elementary_test_results_id as id,
        '['
        || listagg(test_result_rows.result_row, ',') within group (order by test_result_rows.row_index)
        || ']' as test_output_raw
    from test_result_rows
    group by 1
)

select
    elementary_test_results.id as elementary_test_results_id,
    assign_load.load_id as load_id,
    assign_load.state as load_state,
    assign_load.state_description as load_state_description,
    assign_load.uri as load_uri,
    assign_load.recorded_at as load_recorded_at,
    elementary_test_results.invocation_id as test_invocation_id,
    elementary_test_results.detected_at as test_detected_at,
    elementary_test_results.status as test_status,
    elementary_test_results.test_short_name as test_name,
    assign_description.description as test_description,
    collect_test_output.test_output_raw as test_output_raw,
    assign_load.dataset as dataset,
    elementary_test_results.table_name as model,
    assign_field.field as field,
    coalesce(assign_is_single_row.is_single_row, false) as is_single_row

from elementary_test_results
-- inner: only the runs of a load. a setup build or a hand run has no load_id
inner join assign_load using (id)
left join assign_description using (id)
left join assign_field using (id)
left join assign_is_single_row using (id)
left join collect_test_output using (id)
where elementary_test_results.status != 'pass'
