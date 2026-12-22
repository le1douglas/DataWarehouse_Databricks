{#
    the rows of the load whose date range overlaps another row's with the same partition_by, of the load or of silver
    after the load
    - both dates included: ranges that touch, one ending the day the other starts, overlap too, as gold's between
      would give that day to both
    - silver after the load is hypothetical_silver_after_this_load's: the rows of silver the load replaces are left out
    - a null matches nothing, so it is left to not_null
#}
{% test non_overlapping_dates_in_load_and_silver(model, partition_by, start_column, end_column) %}
    with
        after_load as ({{ hypothetical_silver_after_this_load(model) }})

    -- each failing row once, however many rows it overlaps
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
