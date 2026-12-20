{#
    the columns of the model's yml, in order, without row_id
    - the staging yml is the only place types are declared
    - empty while dbt parses
#}
{% macro declared_columns() %}
    {% if not execute %} {{ return([]) }} {% endif %}

    {{ return(model.columns.values() | rejectattr("name", "equalto", "row_id") | list) }}
{% endmacro %}

{#
    col cast to its data_type, or null when it cannot be
    - try_cast: null for a value of the wrong shape, such as 12.5 as an int or 30 February, instead of an error
    - a timestamp, an instant, must also be ISO and end in a zone that cannot be misread. without the check databricks
      would take a time with no zone as the session's (utc), and fail an abbreviation (CST, IST), which can mean more
      than one zone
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

{#
    the final select of stg_<dataset>: row_id unchanged, every other column cast to its declared type
    - n.a (the not_available var) becomes null before the cast, whatever the type, a string too: a value not taken
    - a value that cannot be cast becomes null and fails not_null: every bad row is reported, not only the first
#}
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
