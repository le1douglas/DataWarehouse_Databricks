-- every table and view of dev's schemas dropped: bronze and ctl_loads too, so every load is gone
-- - the schemas and the landing volumes are the bundle's (databricks/databricks.yml) and stay. the volumes' files are
--   deleted by the task before (delete_landing_files)
-- - :schema_prefix: the catalog and the start of its schemas' names. refused for any other than dev.dev
-- - whoever made a relation: a scratch table in one of these schemas goes too
-- - a dropped table takes the foreign keys that point at it along, and can be undropped for 7 days
-- - no transaction: a failure leaves the rest, and the next reset drops them
-- - one script, alone in its file: databricks cuts a file of several statements at each ;, a script's too
begin
    declare dropped int default 0;

    if :schema_prefix != 'dev.dev' then
        select raise_error('schema_prefix ' || :schema_prefix || ': only dev is reset');
    end if;

    -- views first: nothing is left that reads a dropped table
    for relation as
        select
            tables.table_schema,
            tables.table_name,
            if(tables.table_type = 'VIEW', 'view', 'table') as kind
        from dev.information_schema.tables
        where startswith(tables.table_schema, 'dev_')
        order by kind desc, tables.table_schema, tables.table_name
    do
        -- a backtick inside a name is written twice
        execute immediate
            'drop ' || relation.kind || ' if exists dev.`' || replace(relation.table_schema, '`', '``') || '`.`'
            || replace(relation.table_name, '`', '``') || '`';
        set dropped = dropped + 1;
    end for;

    -- the task's output, for whoever looks at the run
    select dropped as dropped_relations;
end;
