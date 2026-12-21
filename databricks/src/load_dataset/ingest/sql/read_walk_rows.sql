-- a walk's rows as they are now, through unity catalog: the query runs on the web apps' database itself
-- - {columns} is filled in by python: the table's columns that bronze gets, quoted. postgres' text reads as a string
-- - lazy: read only as bronze is written (insert_bronze.sql)
select {columns}
from identifier(:table)
