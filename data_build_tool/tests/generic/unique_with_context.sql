{#
    the rows whose column_name another row has too, each row whole, so its row_id names it
    - elementary's expect_column_values_to_be_unique_with_context reads the model's columns from the relation, which a
      draft's check, staging ephemeral, does not have (macros/select_staging_input.sql)
    - a null is left to not_null, as dbt's own unique does
#}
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
