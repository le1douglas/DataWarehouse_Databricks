{#
    the where condition of staging: the rows of the load the job load_dataset names,
    --vars '{load_id: <uuid>}' (databricks/resources/load_dataset.job.yml)
    - without the var, no row: parse, docs and the setup build need no load, and leave staging empty
    - the var must be a uuid: it is written into the sql
    - use: where {{ is_selected_load() }}
#}
{% macro is_selected_load() %}
    {%- set load_id = var("load_id", none) -%}
    {%- if load_id -%}
        {%- if not modules.re.fullmatch("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", load_id) -%}
            {{ exceptions.raise_compiler_error("is_selected_load: load_id is not a uuid: " ~ load_id) }}
        {%- endif -%}
        load_id = '{{ load_id }}'
    {%- else -%} false
    {%- endif -%}
{% endmacro %}
