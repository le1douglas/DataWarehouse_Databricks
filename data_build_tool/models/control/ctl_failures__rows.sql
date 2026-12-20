-- one row per failing row of a test run: which row, which field, the value staging judged and the text of the file
-- - only the runs whose stored rows carry a row_id (is_single_row): ctl_failures__load has the others
-- - failing_value and source_value are null when field names more than one column, or none
{#
    the bronze tables: every brnz_ relation of the bronze schema, read when the model is compiled
    - a new dataset is in at the next build, nothing to add here
    - every one must have the load metadata columns, as every dataset's does: a brnz_ relation without them, such as
      a scratch copy, fails this model for every load, so scratch tables go in another schema
    - not source(): dbt reads a model's sources when it parses, before any query, so the bronze tables are not in
      this model's lineage (dbt docs, OpenMetadata)
    - empty while dbt parses
#}
{%- set bronze_tables = dbt_utils.get_relations_by_pattern(target.schema ~ "_bronze", "brnz_%") %}

with
failures as (select * from {{ ref("ctl_failures") }}),

test_result_rows as (select * from {{ ref("elementary", "test_result_rows") }}),

-- the rows elementary stored for each single row run, one per failing row
-- - result_row: the row as a json object, stored as text. as a map, each value is its json text: a number's digits
list_failing_rows as (
    select
        failures.elementary_test_results_id,
        test_result_rows.result_row as failing_row,
        from_json(test_result_rows.result_row, 'map<string,string>') as failing_row_values
    from failures
    inner join test_result_rows using (elementary_test_results_id)
    where failures.is_single_row
),

assign_row_id as (
    select
        list_failing_rows.*,
        list_failing_rows.failing_row_values['row_id'] as row_id
    from list_failing_rows
),

-- the row as the file sent it, without the load metadata columns: one select per bronze table
-- - a json object as text, every column kept, a null too, but record_index, a column of its own
-- - record_index: the row's place in the web app's draft, from the bronze tables of the datasets a web app writes.
--   null for any other, a file placed by hand
-- - only the failing rows, found by row_id before the json is built: the rest of bronze is read for its row_id alone
-- - every bronze table, not the load's dataset's: a test on gold can fail on a row of another dataset, such as
--   fct_journal_entries' rows in a plants_batches load
collect_source_rows as (
    {%- for bronze_table in bronze_tables %}
        {%- set column_names = adapter.get_columns_in_relation(bronze_table) | map(attribute="name") | list %}
        {%- set has_record_index = "record_index" in column_names %}
        {%- set left_out = var("load_metadata_columns") + (["record_index"] if has_record_index else []) %}
        select
            bronze_row.row_id,
            {% if has_record_index -%}
                try_cast(bronze_row.record_index as int)
            {%- else -%}
                cast(null as int)
            {%- endif %} as record_index,
            to_json(
                struct(bronze_row.* except ({{ left_out | join(", ") }})),
                map('ignoreNullFields', 'false')
            ) as source_row
        from {{ bronze_table }} as bronze_row
        where bronze_row.row_id in (select assign_row_id.row_id from assign_row_id)
        {%- if not loop.last %}
            union all
        {%- endif %}
    {%- endfor %}
),

-- the value of the field: as staging judged it, and as the file sent it
-- - source_value is null for a field bronze does not have, such as absolute_position
assign_values as (
    select
        assign_row_id.elementary_test_results_id,
        assign_row_id.row_id,
        assign_row_id.failing_row_values[failures.field] as failing_value,
        from_json(collect_source_rows.source_row, 'map<string,string>')[failures.field] as source_value
    from assign_row_id
    inner join failures using (elementary_test_results_id)
    left join collect_source_rows using (row_id)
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
    assign_row_id.row_id as row_id,
    collect_source_rows.record_index as record_index,
    assign_values.failing_value as failing_value,
    assign_values.source_value as source_value,
    assign_row_id.failing_row as failing_row,
    collect_source_rows.source_row as source_row

from assign_row_id
inner join failures using (elementary_test_results_id)
left join collect_source_rows using (row_id)
left join assign_values using (elementary_test_results_id, row_id)

-- newest load first, its rows together, in the draft's order when the source gave it
order by load_recorded_at desc, load_id, record_index
