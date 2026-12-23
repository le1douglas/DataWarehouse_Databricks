{#
    the input of staging, its first select: the rows its data tests judge, every column bronze's, and row_id
    - with the var load_id, a load: bronze's rows of that load, as the job load_dataset names it,
      --vars '{load_id: <the run id>}' (databricks/resources/load_dataset.job.yml)
      - the var must be digits, the job's run id ({{job.run_id}}): it is written into the sql. a broken reference in
        the job arrives as its own text, and is refused here
    - with the var draft, a web app's draft: its table in the web apps' database, as unity catalog reads it, the catalog
      webapps_<catalog>, the dataset's schema, the table named by the parameter :draft when the query runs, so that
      one compile serves every draft (setup_warehouse's compile of the checks, databricks/resources/setup_warehouse.job.yml)
      - its columns are bronze's but row_id and load_id, and record_index, its key: record_index is the row_id, so a
        failure's row_id is the draft's row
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
        {%- set webapps_schema = "webapps_" ~ target.database ~ "." ~ model.name | replace("stg_", "", 1) -%}
        select draft_row.*, draft_row.record_index as row_id
        from identifier('{{ webapps_schema }}.' || :draft) as draft_row
    {%- else -%}
        {%- if load_id and not modules.re.fullmatch("[0-9]+", load_id | string) -%}
            {{ exceptions.raise_compiler_error("select_staging_input: load_id is not a run id: " ~ load_id) }}
        {%- endif -%}
        select *
        from {{ bronze_table }}
        where {{ "load_id = '" ~ load_id ~ "'" if load_id else "false" }}
    {%- endif -%}
{% endmacro %}
