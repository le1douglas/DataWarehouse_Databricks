{#
    the where condition of staging: the rows of the load the job load_dataset names,
    --vars '{load_id: <the run id>}' (databricks/resources/load_dataset.job.yml)
    - without the var, no row: parse, docs and the setup build need no load, and leave staging empty
    - the var must be digits, the job's run id ({{job.run_id}}): it is written into the sql. a broken reference in the
      job arrives as its own text, and is refused here
    - use: where {{ is_selected_load() }}
#}
{% macro is_selected_load() %}
    {%- set load_id = var("load_id", none) -%}
    {%- if load_id -%}
        {%- if not modules.re.fullmatch("[0-9]+", load_id | string) -%}
            {{ exceptions.raise_compiler_error("is_selected_load: load_id is not a run id: " ~ load_id) }}
        {%- endif -%}
        load_id = '{{ load_id }}'
    {%- else -%} false
    {%- endif -%}
{% endmacro %}
