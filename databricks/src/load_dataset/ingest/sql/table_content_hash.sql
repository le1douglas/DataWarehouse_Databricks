-- ordered by record_index: the same rows give the same hash, whatever order postgres returns them in
-- no rows: the hash of empty text, refused by audit's row count test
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
