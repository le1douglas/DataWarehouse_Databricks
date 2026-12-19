-- the file's rows into brnz_<dataset>, every value a string, in one statement: one commit, all rows or none
-- - {columns} is filled in by python: bronze's own column names in the header's order, after the
--   header was checked against them. every value is a bound parameter, the table's name too
-- - :schema names the header's columns in its order, each a string: read_files maps a csv's fields by position
-- - row_id: a new uuid per row, given here. load_id: the run's
-- - how the file is read:
--   - header: the first line, skipped. multiLine: a quoted value may hold a line break
--   - escape: a quote inside a quoted value is written twice, "a ""quoted"" word", as excel writes it
--   - FAILFAST: a row with more or fewer fields than the header fails with FAILED_READ_FILE, instead of a row of nulls
--   - schemaEvolutionMode none: no _rescued_data column
--   - an empty field reads as null. spaces around a value are kept. a byte order mark and \r\n line ends are read
insert into identifier(:schema_prefix || '_bronze.brnz_' || :dataset) (row_id, load_id, {columns})
select
    uuid() as row_id,
    :load_id as load_id,
    {columns}
from
    read_files(
        :path,
        format => 'csv',
        header => true,
        schema => :schema,
        multiLine => true,
        escape => '"',
        mode => 'FAILFAST',
        schemaEvolutionMode => 'none'
    )
