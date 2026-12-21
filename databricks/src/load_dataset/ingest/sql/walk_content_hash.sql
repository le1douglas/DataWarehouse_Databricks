-- the sha256 of a walk's rows, what a load of them sends: every row as json, its columns in the table's order, null as
-- null, the rows in record_index order, one per line
-- - an ordered aggregation: the same rows give the same hash, whatever order postgres returns them in
-- - {columns} is filled in by python: the table's columns that bronze gets, quoted
-- - no rows: the hash of empty text. the load's row count test refuses it, in audit
select
    sha2(
        array_join(
            transform(
                array_sort(
                    collect_list(
                        named_struct(
                            'position', walk_rows.record_index::int,
                            'text', to_json(struct({columns}), map('ignoreNullFields', 'false'))
                        )
                    )
                ),
                walk_row -> walk_row.text
            ),
            '\n'
        ),
        256
    ) as content_hash
from identifier(:table) as walk_rows
