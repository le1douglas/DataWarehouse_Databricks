{#
    load_id must be digits, as it is written into the sql: a broken job reference arrives as its own text
    draft: the rows come as the parameter :draft, so one compile serves every draft. record_index is the row_id, so a
    failure names the draft's row
    neither: no row, so parse, docs and the setup build leave staging empty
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
