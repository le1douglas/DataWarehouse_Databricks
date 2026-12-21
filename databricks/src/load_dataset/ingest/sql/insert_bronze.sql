-- the delivery's rows into brnz_<dataset>, every value a string, in one statement: one commit, all rows or none
-- - {columns} is filled in by python: bronze's own column names in the delivery's order, after they were checked
--   against them. every value is a bound parameter, the table's name too
-- - :rows_view: the session's view of the delivery's rows, its source's (delivery.py), read here for the first time
-- - row_id: a new uuid per row, given here. load_id: the run's
insert into identifier(:schema_prefix || '_bronze.brnz_' || :dataset) (row_id, load_id, {columns})
select
    uuid() as row_id,
    :load_id as load_id,
    {columns}
from identifier(:rows_view)
