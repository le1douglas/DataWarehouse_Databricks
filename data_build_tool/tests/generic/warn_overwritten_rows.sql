{#
    the rows of the load whose unique_key is already in silver under another row_id: the rows silver will replace
    - silver is read from the graph, not ref: a ref would run the test after silver had replaced the rows
    - its severity is the load's: the var allow_overwrite, the job's parameter of that name, true or false as text
      - true: a warning, the rows listed and replaced. the answer yes to the web app's question, or a file sent by
        hand to correct the day
      - false, or no var: an error, which refuses the load like any other test, its rows listed. a day's rows are
        replaced only when the load says so
#}
{% test warn_overwritten_rows(model) %}
    {{
        config(
            severity=("warn" if var("allow_overwrite", "false") | string | lower == "true" else "error"),
            meta={"description": "this row overwrites the row with the same key in silver"},
        )
    }}
    {# none while dbt parses: the test is a placeholder #}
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
