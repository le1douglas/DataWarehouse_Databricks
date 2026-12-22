{#
    the rows of the load whose columns equal another row, of the load or of silver after the load
    - columns: column names or expressions with no table alias, such as the local day of date_time
    - silver after the load is hypothetical_silver_after_this_load's: the rows of silver the load replaces are left out
    - a null equals nothing, so it is left to not_null
#}
{% test unique_columns_in_load_and_silver(model, columns) %}
    with
        -- the load's values, one numbered column per entry of columns
        load_values as (
            select row_id {%- for column in columns %}, {{ column }} as value_{{ loop.index }} {%- endfor %}
            from {{ model }}
        ),

        -- the same values in what silver would hold after the load
        after_load_values as (
            select row_id {%- for column in columns %}, {{ column }} as value_{{ loop.index }} {%- endfor %}
            from ({{ hypothetical_silver_after_this_load(model) }}) as after_load
        )

    -- each failing row once, however many rows it clashes with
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

{#
    unique_columns_in_load_and_silver on unique_key, read from slvr_<dataset>.yml, so it takes no columns
    - in practice it checks the load alone: a key already in silver is warn_overwritten_rows's, which refuses it or
      lets it be replaced (allow_overwrite)
#}
{% test unique_business_key_in_load_and_silver(model) %}
    {# none while dbt parses: the test is a placeholder #}
    {% set silver = get_silver_of_staging(model) %}

    {{ test_unique_columns_in_load_and_silver(model, silver.unique_key if silver else []) }}
{% endtest %}
