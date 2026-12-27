-- whoever made a relation: a scratch table in these schemas goes too
-- a dropped table takes the foreign keys pointing at it along, and can be undropped for 7 days
-- one script, alone in its file: databricks cuts a file at each ;, a script's too
begin
    declare dropped int default 0;

    if :schema_prefix != 'dev.dev' then
        select raise_error('schema_prefix ' || :schema_prefix || ': only dev is reset');
    end if;

    -- views first: none is left reading a dropped table
    for relation as
        select
            tables.table_schema,
            tables.table_name,
            if(tables.table_type = 'VIEW', 'view', 'table') as kind
        from dev.information_schema.tables
        where startswith(tables.table_schema, 'dev_')
        order by kind desc, tables.table_schema, tables.table_name
    do
        execute immediate
            'drop ' || relation.kind || ' if exists dev.`' || replace(relation.table_schema, '`', '``') || '`.`'
            || replace(relation.table_name, '`', '``') || '`';
        set dropped = dropped + 1;
    end for;

    -- shown in the run's output
    select dropped as dropped_relations;
end;
