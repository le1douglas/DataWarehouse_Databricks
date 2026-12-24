{#
    silver is read from the graph, not ref: a ref would run the test after silver had replaced the rows
    allow_overwrite true makes it a warning, the rows replaced. otherwise an error, which refuses the load
#}
{% test warn_overwritten_rows(model) %}
    {{
        config(
            severity=("warn" if var("allow_overwrite", "false") | string | lower == "true" else "error"),
            meta={"description": "this row overwrites the row with the same key in silver"},
        )
    }}
    {% set silver = get_silver_of_staging(model) %}

    {% if silver is none %}
        select * from {{ model }} where false
    {% else %}
        select latest.*, replaced.row_id as replaced_row_id
        from {{ model }} as latest
        inner join {{ silver.relation }} as replaced
            on
            {%- for column in silver.unique_key %}
                {{ "and " if not loop.first }}latest.{{ column }} = replaced.{{ column }}
            {%- endfor %}
        where latest.row_id <> replaced.row_id
    {% endif %}
{% endtest %}
