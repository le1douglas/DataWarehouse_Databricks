{# columns: names or expressions with no table alias #}
{% test unique_columns_in_load_and_silver(model, columns) %}
    with
        load_values as (
            select row_id {%- for column in columns %}, {{ column }} as value_{{ loop.index }} {%- endfor %}
            from {{ model }}
        ),

        after_load_values as (
            select row_id {%- for column in columns %}, {{ column }} as value_{{ loop.index }} {%- endfor %}
            from ({{ hypothetical_silver_after_this_load(model) }}) as after_load
        )

    select latest.*
    from {{ model }} as latest
    where
        exists (
            select 1
            from load_values as mine
            join
                after_load_values as other on mine.row_id <> other.row_id
                {%- for column in columns %}
                    and mine.value_{{ loop.index }} = other.value_{{ loop.index }}
                {%- endfor %}
            where mine.row_id = latest.row_id
        )
{% endtest %}

{# in practice it checks the load alone: a key already in silver is warn_overwritten_rows's #}
{% test unique_business_key_in_load_and_silver(model) %}
    {% set silver = get_silver_of_staging(model) %}

    {{ test_unique_columns_in_load_and_silver(model, silver.unique_key if silver else []) }}
{% endtest %}
