-- one row per failing row of a test run: which row, which field, the value staging judged and the text of the file
-- - only the runs whose stored rows carry a row_id (is_single_row): ctl_failures__load has the others
-- - failing_value and source_value are null when field names more than one column, or none
-- - field_sources: each column field names, traced back to the delivery's columns it is made from and their text,
--   by dbt's column lineage of staging, which setup_warehouse writes into a volume (resources/setup_warehouse.yml)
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
{#
    dbt's column lineage of the staging models, as setup_warehouse's compile wrote it (dbt's information schema)
    - the volume is the bundle's (databricks/databricks.yml), the catalog's own, as the schemas are
    - read at each query: a setup writes the file again, and the next query reads the new one
#}
{%- set staging_lineage_file = "/Volumes/" ~ target.database ~ "/" ~ target.schema
    ~ "_control/staging_lineage/info_schema/v1/dbt.column_lineage.parquet" %}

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

-- each staging column → the delivery's columns it is made from, by model
-- - from bronze only, the sources, without the load metadata columns, which the delivery never sends
-- - a column made from none of them, such as row_id, has no row here
staging_lineage as (
    select
        lineage.child_node_unique_id,
        lineage.child_column_name,
        lineage.parent_column_name
    from read_files('{{ staging_lineage_file }}', format => 'parquet') as lineage
    where
        lineage.parent_node_unique_id like 'source.%'
        and lineage.parent_column_name not in ('{{ var("load_metadata_columns") | join("', '") }}')
),

-- each column field names, of each failing row: field is one column, or several joined by ", "
split_field as (
    select
        assign_row_id.elementary_test_results_id,
        assign_row_id.row_id,
        failures.model,
        explode(split(failures.field, ', ')) as field_column
    from assign_row_id
    inner join failures using (elementary_test_results_id)
    where failures.field is not null
),

-- the row as the delivery sent it, each column → its text, the columns in bronze's order
list_sent_values as (
    select
        collect_source_rows.row_id,
        from_json(collect_source_rows.source_row, 'map<string,string>') as sent_values
    from collect_source_rows
),

-- each column field names, of each failing row → each delivery column it comes from, its place in bronze and its text
-- - a column with no lineage, such as one the lineage does not know yet, has a single row with no column
trace_field_column as (
    select
        split_field.elementary_test_results_id,
        split_field.row_id,
        split_field.field_column,
        staging_lineage.parent_column_name as sent_column,
        array_position(map_keys(list_sent_values.sent_values), staging_lineage.parent_column_name) as sent_place,
        list_sent_values.sent_values[staging_lineage.parent_column_name] as sent_text
    from split_field
    left join staging_lineage
        on
            staging_lineage.child_node_unique_id = 'model.{{ project_name }}.' || split_field.model
            and staging_lineage.child_column_name = split_field.field_column
    left join list_sent_values using (row_id)
),

-- each column field names → its delivery columns and their texts, in bronze's order
-- - array_sort sorts the structs by their first field, the place. .entry: each struct's entry, in that order
-- - a column with no lineage: an empty map, as nothing is collected, nothing to trace
group_sent_columns as (
    select
        trace_field_column.elementary_test_results_id,
        trace_field_column.row_id,
        trace_field_column.field_column,
        map_from_entries(
            array_sort(
                collect_list(
                    struct(
                        trace_field_column.sent_place,
                        struct(trace_field_column.sent_column, trace_field_column.sent_text) as entry
                    )
                ) filter (where trace_field_column.sent_column is not null)
            ).entry
        ) as sources
    from trace_field_column
    group by trace_field_column.elementary_test_results_id, trace_field_column.row_id, trace_field_column.field_column
),

-- every column field names, of each failing row, with its sources: a json object as text, as failing_row and
-- source_row, {"absolute_position": {"room": "A", "bench": "1", "spot": "2"}}
assign_field_sources as (
    select
        group_sent_columns.elementary_test_results_id,
        group_sent_columns.row_id,
        to_json(map_from_entries(collect_list(struct(group_sent_columns.field_column, group_sent_columns.sources))))
            as field_sources
    from group_sent_columns
    group by group_sent_columns.elementary_test_results_id, group_sent_columns.row_id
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
    assign_field_sources.field_sources as field_sources,
    assign_row_id.failing_row as failing_row,
    collect_source_rows.source_row as source_row

from assign_row_id
inner join failures using (elementary_test_results_id)
left join collect_source_rows using (row_id)
left join assign_values using (elementary_test_results_id, row_id)
left join assign_field_sources using (elementary_test_results_id, row_id)

-- newest load first, its rows together, in the draft's order when the source gave it
order by load_recorded_at desc, load_id, record_index
