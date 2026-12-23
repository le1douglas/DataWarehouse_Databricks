-- the sha256 of a table's rows, what a load of them sends: every row as json, its columns in the table's order, null as
-- null, the rows in record_index order, one per line
-- - an ordered aggregation: the same rows give the same hash, whatever order postgres returns them in
-- - {columns} is filled in by python: the table's columns, quoted
-- - no rows: the hash of empty text. the load's row count test refuses it, in audit
select
    sha2(
        array_join(
            transform(
                array_sort(
                    collect_list(
                        named_struct(
                            'position', table_rows.record_index::int,
                            'text', to_json(struct({columns}), map('ignoreNullFields', 'false'))
                        )
                    )
                ),
                table_row -> table_row.text
            ),
            '\n'
        ),
        256
    ) as content_hash
from identifier(:table) as table_rows
