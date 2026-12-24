{#
    every column by name in both halves: databricks documents no union by name
    the columns from staging's yml in dbt's graph: a draft's check, staging ephemeral, has no relation to read them from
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
