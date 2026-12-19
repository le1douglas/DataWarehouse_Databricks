-- the columns of brnz_<dataset>, in its order: no row when there is no such table
select columns.column_name
from identifier(split_part(:schema_prefix, '.', 1) || '.information_schema.columns') as columns
where
    columns.table_schema = split_part(:schema_prefix, '.', 2) || '_bronze'
    and columns.table_name = 'brnz_' || :dataset
order by columns.ordinal_position
