# column level lineage: each staging column → the delivery's columns it is made from
# - a failure's field is a staging column: absolute_position comes from room, bench and spot, local_date from
#   date_time. the user fixes the delivery's columns
# - from the text of the staging view, with sqlglot. not stored in the warehouse
from sqlglot import exp, parse_one
from sqlglot.lineage import lineage


def get_staging_lineage(view_text: str, bronze_columns: list[str], file_columns: list[str]) -> dict[str, list[str]]:
    # view_text: stg_<dataset> as databricks keeps it, selecting from its one bronze table
    # bronze_columns: every column of the bronze table. file_columns: those a delivery sends
    # - each staging column → its delivery's columns, in file_columns' order
    # - a column made only from the load metadata columns, such as row_id, has none
    # - the bronze table's columns come from here: select_load is a select *
    # - unnest: dbt puts the view's select in parentheses
    query = parse_one(view_text, dialect="databricks").unnest()
    (bronze,) = [table for table in query.find_all(exp.Table) if table.name.startswith("brnz_")]
    schema = {bronze.catalog: {bronze.db: {bronze.name: dict.fromkeys(bronze_columns, "string")}}}
    result = {}
    for select in query.selects:
        column = select.alias_or_name
        root = lineage(column, query, schema=schema, dialect="databricks")
        # the leaves: the bronze table's columns, named <table>.<column>
        leaves = {node.name.split(".")[-1] for node in root.walk() if not node.downstream}
        result[column] = [name for name in file_columns if name in leaves]
    return result
