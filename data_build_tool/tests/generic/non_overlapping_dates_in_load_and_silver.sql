{# both dates included: ranges that touch overlap too, as gold's between would give that day to both #}
{% test non_overlapping_dates_in_load_and_silver(model, partition_by, start_column, end_column) %}
    with
        after_load as ({{ hypothetical_silver_after_this_load(model) }})

    select latest.*
    from {{ model }} as latest
    where
        exists (
            select 1
            from after_load as other
            where
                other.row_id <> latest.row_id
                and other.{{ partition_by }} = latest.{{ partition_by }}
                and other.{{ start_column }} <= latest.{{ end_column }}
                and latest.{{ start_column }} <= other.{{ end_column }}
        )
{% endtest %}
