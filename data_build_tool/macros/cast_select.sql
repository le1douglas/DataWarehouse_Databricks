{% macro declared_columns() %}
    {% if not execute %} {{ return([]) }} {% endif %}

    {{ return(model.columns.values() | rejectattr("name", "equalto", "row_id") | list) }}
{% endmacro %}

{#
    a timestamp must be ISO with a zone that cannot be misread: databricks would take one without a zone as utc's,
    and fail an abbreviation such as CST, which can mean more than one zone
#}
{% macro cast_or_null(col) %}
    {%- set name = adapter.quote(col.name) %}
    {%- if (col.data_type | lower).startswith("timestamp") -%}
        case
            when {{ name }} rlike r'^\d{4}-\d{2}-\d{2}[T ]([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+)?)? ?(Z|[+-]\d{2}(:?\d{2})?|UTC|[A-Za-z_]+(/[A-Za-z0-9_+-]+)+)$'
            then try_cast({{ name }} as {{ col.data_type }})
        end
    {%- else -%}
        try_cast({{ name }} as {{ col.data_type }})
    {%- endif %}
{% endmacro %}

{# a value that cannot be cast becomes null and fails not_null, so every bad row is reported, not only the first #}
{% macro cast_select(cte) %}
select
    row_id
    {%- for col in declared_columns() %}
        {%- set name = adapter.quote(col.name) %}
    , case
        when {{ name }} = '{{ var("not_available") }}' then null
        else {{ cast_or_null(col) }}
    end as {{ name }}
    {%- endfor %}
from {{ cte }}
{% endmacro %}
