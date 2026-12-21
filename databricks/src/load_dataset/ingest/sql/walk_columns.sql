-- the columns of a walk's table in the web apps' catalog, in its order: no row when there is no such table
-- - :table: catalog.schema.table, the schema the dataset's, the table the walk's
select columns.column_name
from identifier(split_part(:table, '.', 1) || '.information_schema.columns') as columns
where
    columns.table_schema = split_part(:table, '.', 2)
    and columns.table_name = split_part(:table, '.', 3)
order by columns.ordinal_position
