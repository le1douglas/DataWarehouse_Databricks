-- one statement, so all rows or none. {columns} is filled by python, after the check against bronze's columns
insert into identifier(:schema_prefix || '_bronze.brnz_' || :dataset) (row_id, load_id, {columns})
select
    uuid() as row_id,
    :load_id as load_id,
    {columns}
from identifier(:rows_view)
