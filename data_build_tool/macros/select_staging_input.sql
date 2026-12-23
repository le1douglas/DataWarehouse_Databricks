{#
    the input of staging, its first select: the rows its data tests judge, every column bronze's, and row_id
    - with the var load_id, a load: bronze's rows of that load, as the job load_dataset names it,
      --vars '{load_id: <the run id>}' (databricks/resources/load_dataset.job.yml)
      - the var must be digits, the job's run id ({{job.run_id}}): it is written into the sql. a broken reference in
        the job arrives as its own text, and is refused here
    - with the var draft, a draft's rows, given by whoever checks them as the parameter :draft when the query runs, a
      json array of objects, each value text, so that one compile serves every draft (setup_warehouse's compile of the
      checks, databricks/resources/setup_warehouse.job.yml)
      - each row's keys are bronze's columns but row_id and load_id, and record_index, the row's place in the draft:
        record_index is the row_id, so a failure's row_id is the draft's row. a key missing is null, one not bronze's
        is left out
      - bronze's columns read from its table as the checks compile: it exists by then (create_tables.sql). no
        relation is read as the check runs, so the warehouse reads the draft once, from the parameter
    - neither: no row. parse, docs and the setup build need no load, and leave staging empty
    - both: an error, a build of a load is never a check
    - use: select_load as ({{ select_staging_input(source("bronze", "brnz_<dataset>")) }})
#}
{% macro select_staging_input(bronze_table) %}
    {%- set load_id = var("load_id", none) -%}
    {%- set is_draft = var("draft", false) -%}
    {%- if load_id and is_draft -%}
        {{ exceptions.raise_compiler_error("select_staging_input: both the vars load_id and draft") }}
    {%- endif -%}
    {%- if is_draft -%}
        {%- set fields = ["`record_index`: string"] -%}
        {%- for column in adapter.get_columns_in_relation(bronze_table) -%}
            {%- if column.name not in ("row_id", "load_id") -%}
                {%- do fields.append("`" ~ column.name ~ "`: string") -%}
            {%- endif -%}
        {%- endfor -%}
        select draft_row.*, draft_row.record_index as row_id
        from inline(from_json(:draft, 'array<struct<{{ fields | join(", ") }}>>')) as draft_row
    {%- else -%}
        {%- if load_id and not modules.re.fullmatch("[0-9]+", load_id | string) -%}
            {{ exceptions.raise_compiler_error("select_staging_input: load_id is not a run id: " ~ load_id) }}
        {%- endif -%}
        select *
        from {{ bronze_table }}
        where {{ "load_id = '" ~ load_id ~ "'" if load_id else "false" }}
    {%- endif -%}
{% endmacro %}
