-- the file's rows, every value a string: a csv's fields mapped by position to :schema, the header's names in its
-- order, each a string
-- - lazy: read only as bronze is written (insert_bronze.sql)
-- - how the file is read:
--   - header: the first line, skipped. multiLine: a quoted value may hold a line break
--   - escape: a quote inside a quoted value is written twice, "a ""quoted"" word", as excel writes it
--   - FAILFAST: a row with more or fewer fields than the header fails with FAILED_READ_FILE, instead of a row of nulls
--   - schemaEvolutionMode none: no _rescued_data column
--   - an empty field reads as null. spaces around a value are kept. a byte order mark and \r\n line ends are read
select *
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
