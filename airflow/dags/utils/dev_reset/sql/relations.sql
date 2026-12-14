-- the tables and views of the warehouse's schemas (dw_), in the connection's catalog: what a reset drops
-- - the schemas and the landing volumes are the bundle's (databricks_bundle/databricks.yml) and stay. dw_landing
--   holds volumes only, no table, so its files stay too
-- - views first: nothing is left that reads a dropped table
select
    tables.table_schema,
    tables.table_name,
    tables.table_type = 'VIEW' as is_view
from information_schema.tables
where startswith(tables.table_schema, 'dw_')
order by is_view desc, tables.table_schema, tables.table_name
