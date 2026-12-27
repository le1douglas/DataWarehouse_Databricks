{# dbt_utils.relationships_where returns only the value: this returns the whole row, so its row_id names it #}
{% test relationships_where_with_context(model, column_name, to, field, to_condition) %}
    select child.*
    from {{ model }} as child
    left join (select {{ field }} from {{ to }} where {{ to_condition }}) as parent
        on child.{{ column_name }} = parent.{{ field }}
    where child.{{ column_name }} is not null and parent.{{ field }} is null
{% endtest %}
