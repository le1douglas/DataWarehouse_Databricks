{#
    a select of what silver would hold if the load in staging were published: every row of the load, and every row of
    silver the load does not replace
    - nothing is written: audit runs it before publish, so a test can judge the load against silver as it would be
    - the merge's rule restated, by silver's unique_key (slvr_<dataset>.yml): a row of silver with the key of a row of
      the load is replaced, so it is left out
    - whole rows, every column listed by name in both halves, so the union does not depend on the order of silver's
      columns. databricks documents no union by name
      - the columns of staging's yml, from dbt's graph, every one declared there (its contract): not read from the
        relation, which a draft's check, staging ephemeral, does not have (macros/select_staging_input.sql)
    - a placeholder while dbt parses, as silver is none then
#}
{% macro hypothetical_silver_after_this_load(model) %}
    {% set silver = get_silver_of_staging(model) %}
    {% set relation = silver.relation if silver else none %}
    {% set unique_key = silver.unique_key if silver else [] %}
    {% set staging = graph.nodes.get("model." ~ project_name ~ "." ~ model.identifier) if execute else none %}
    {% set quoted = [] %}
    {% for name in (staging.columns.keys() if staging else []) %} {% do quoted.append(adapter.quote(name)) %} {% endfor %}
    {% set columns = quoted | join(", ") if quoted else "*" %}

    select {{ columns }}
    from {{ model }}
    union all
    select {{ columns }}
    from {{ relation }} as kept
    where
        not exists (
            select 1
            from {{ model }} as replacing
            where
                {%- for column in unique_key %}
                    {{ "and " if not loop.first }}replacing.{{ column }} = kept.{{ column }}
                {%- endfor %}
        )
{% endmacro %}
