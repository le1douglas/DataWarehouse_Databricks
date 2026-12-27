{# silver's table must exist: a load audited before the setup build stops here, and is refused #}
{% macro get_silver_of_staging(model) %}
    {% if not execute %} {{ return(none) }} {% endif %}

    {% if not model.identifier.startswith("stg_") %}
        {{ exceptions.raise_compiler_error("get_silver_of_staging: " ~ model.identifier ~ " is not a staging model") }}
    {% endif %}

    {% set silver_name = "slvr_" ~ model.identifier[4:] %}
    {% set node = graph.nodes.get("model." ~ project_name ~ "." ~ silver_name) %}

    {% if node is none or not node.config.unique_key %}
        {{
            exceptions.raise_compiler_error(
                model.identifier ~ ": " ~ silver_name ~ " has not been found or has no unique_key"
            )
        }}
    {% endif %}

    {% set relation = adapter.get_relation(node.database, node.schema, node.alias) %}

    {% if relation is none %}
        {{
            exceptions.raise_compiler_error(
                model.identifier ~ ": " ~ silver_name ~ " does not exist: run the setup build first"
            )
        }}
    {% endif %}

    {# a list, or a single column name #}
    {% set unique_key = node.config.unique_key %}

    {{
        return(
            {
                "node": node,
                "relation": relation,
                "unique_key": [unique_key] if unique_key is string else unique_key,
            }
        )
    }}
{% endmacro %}
