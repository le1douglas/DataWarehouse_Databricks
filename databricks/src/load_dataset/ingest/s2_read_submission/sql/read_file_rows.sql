-- escape: a quote inside a quoted value is written twice, as excel writes it
-- FAILFAST: a row with more or fewer fields than the header fails, instead of reading as nulls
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
