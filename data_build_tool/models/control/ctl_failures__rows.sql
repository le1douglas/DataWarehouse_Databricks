-- one row per failing row of a test run: which row, which field, the value staging judged and the text of the file
-- - only the runs whose stored rows carry a row_id (is_single_row): ctl_failures__load has the others
-- - failing_value and source_value are null when field names more than one column, or none
-- - field_sources: each column field names, traced back to the delivery's columns it is made from and their text,
--   by dbt's column lineage of staging, which setup_warehouse writes into a volume (resources/setup_warehouse.job.yml)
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

-- the rows elementary stored for each single row run, one per failing row, with the run's columns
-- - result_row: the row as a json object, stored as text. as a map, each value is its json text: a number's digits
-- - the chain is read twice below, by the final select and by the field's sources: what each copy does is kept to
--   the load's rows, as the reader's load_id reaches both (ctl_failures)
list_failing_rows as (
    select
        failures.*,
        test_result_rows.result_row as failing_row,
        from_json(test_result_rows.result_row, 'map<string,string>') as failing_row_values,
        from_json(test_result_rows.result_row, 'map<string,string>')['row_id'] as row_id
    from failures
    inner join test_result_rows using (elementary_test_results_id)
    where failures.is_single_row
),

-- every row of bronze as the delivery sent it, without the load metadata columns: one select per bronze table
-- - a json object as text, every column kept, a null too, but record_index, a column of its own
-- - record_index: the row's place in the web app's draft, from the bronze tables of the datasets a web app writes.
--   null for any other, a file placed by hand
-- - every bronze table, not the load's dataset's: a test on gold can fail on a row of another dataset, such as
--   fct_journal_entries' rows in a plants_batches load. the failing rows are found by the join below
read_bronze_rows as (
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
        {%- if not loop.last %}
            union all
        {%- endif %}
    {%- endfor %}
),

-- each failing row with the row the delivery sent, and the field's value both ways
-- - failing_value: as staging judged it. source_value: as the delivery sent it, null for a field bronze does not
--   have, such as absolute_position. both null when field names more than one column, or none
-- - sent_values: the sent row, each column → its text, in bronze's order
attach_source_rows as (
    select
        list_failing_rows.*,
        read_bronze_rows.record_index,
        read_bronze_rows.source_row,
        from_json(read_bronze_rows.source_row, 'map<string,string>') as sent_values,
        list_failing_rows.failing_row_values[list_failing_rows.field] as failing_value,
        from_json(read_bronze_rows.source_row, 'map<string,string>')[list_failing_rows.field] as source_value
    from list_failing_rows
    left join read_bronze_rows using (row_id)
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
        attach_source_rows.load_id,
        attach_source_rows.elementary_test_results_id,
        attach_source_rows.row_id,
        attach_source_rows.model,
        attach_source_rows.sent_values,
        explode(split(attach_source_rows.field, ', ')) as field_column
    from attach_source_rows
    where attach_source_rows.field is not null
),

-- each column field names, of each failing row → each delivery column it comes from, its place in bronze and its text
-- - a column with no lineage, such as one the lineage does not know yet, has a single row with no column
trace_field_column as (
    select
        split_field.load_id,
        split_field.elementary_test_results_id,
        split_field.row_id,
        split_field.field_column,
        staging_lineage.parent_column_name as sent_column,
        array_position(map_keys(split_field.sent_values), staging_lineage.parent_column_name) as sent_place,
        split_field.sent_values[staging_lineage.parent_column_name] as sent_text
    from split_field
    left join staging_lineage
        on
            staging_lineage.child_node_unique_id = 'model.{{ project_name }}.' || split_field.model
            and staging_lineage.child_column_name = split_field.field_column
),

-- each column field names → its delivery columns and their texts, in bronze's order
-- - array_sort sorts the structs by their first field, the place. .entry: each struct's entry, in that order
-- - a column with no lineage: an empty map, as nothing is collected, nothing to trace
group_sent_columns as (
    select
        trace_field_column.load_id,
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
    group by
        trace_field_column.load_id,
        trace_field_column.elementary_test_results_id,
        trace_field_column.row_id,
        trace_field_column.field_column
),

-- every column field names, of each failing row, with its sources: a json object as text, as failing_row and
-- source_row, {"absolute_position": {"room": "A", "bench": "1", "spot": "2"}}
-- - grouped by load_id too, so that the reader's load_id reaches this copy of the chain, through the join below
assign_field_sources as (
    select
        group_sent_columns.load_id,
        group_sent_columns.elementary_test_results_id,
        group_sent_columns.row_id,
        to_json(map_from_entries(collect_list(struct(group_sent_columns.field_column, group_sent_columns.sources))))
            as field_sources
    from group_sent_columns
    group by group_sent_columns.load_id, group_sent_columns.elementary_test_results_id, group_sent_columns.row_id
)

select
    attach_source_rows.load_id as load_id,
    attach_source_rows.load_state as load_state,
    attach_source_rows.load_state_description as load_state_description,
    attach_source_rows.load_uri as load_uri,
    attach_source_rows.load_recorded_at as load_recorded_at,
    attach_source_rows.test_invocation_id as test_invocation_id,
    attach_source_rows.test_detected_at as test_detected_at,
    attach_source_rows.test_status as test_status,
    attach_source_rows.test_name as test_name,
    attach_source_rows.test_description as test_description,
    attach_source_rows.test_output_raw as test_output_raw,
    attach_source_rows.dataset as dataset,
    attach_source_rows.model as model,
    attach_source_rows.field as field,
    attach_source_rows.row_id as row_id,
    attach_source_rows.record_index as record_index,
    attach_source_rows.failing_value as failing_value,
    attach_source_rows.source_value as source_value,
    assign_field_sources.field_sources as field_sources,
    attach_source_rows.failing_row as failing_row,
    attach_source_rows.source_row as source_row

from attach_source_rows
left join assign_field_sources using (load_id, elementary_test_results_id, row_id)

-- newest load first, its rows together, in the draft's order when the source gave it
order by load_recorded_at desc, load_id, record_index
