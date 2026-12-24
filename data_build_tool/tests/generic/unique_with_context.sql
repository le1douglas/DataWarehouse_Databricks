{# not elementary's: it reads the columns from the relation, which a draft's check, staging ephemeral, does not have #}
{% test unique_with_context(model, column_name) %}
    select *
    from {{ model }}
    where
        {{ column_name }} in (
            select {{ column_name }}
            from {{ model }}
            where {{ column_name }} is not null
            group by {{ column_name }}
            having count(*) > 1
        )
{% endtest %}
