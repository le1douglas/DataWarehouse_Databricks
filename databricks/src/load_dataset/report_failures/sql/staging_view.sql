-- the text of the view stg_<dataset>, as audit made it, and the columns of its bronze table, in their order
-- - view_definition: null for anyone but the view's owner, the jobs' identity
select
    views.view_definition,
    (
        select
            transform(
                array_sort(collect_list(struct(columns.ordinal_position, columns.column_name))),
                place -> place.column_name
            )
        from identifier(split_part(:schema_prefix, '.', 1) || '.information_schema.columns') as columns
        where
            columns.table_schema = split_part(:schema_prefix, '.', 2) || '_bronze'
            and columns.table_name = 'brnz_' || :dataset
    ) as bronze_columns
from identifier(split_part(:schema_prefix, '.', 1) || '.information_schema.views') as views
where
    views.table_schema = split_part(:schema_prefix, '.', 2) || '_bronze'
    and views.table_name = 'stg_' || :dataset
