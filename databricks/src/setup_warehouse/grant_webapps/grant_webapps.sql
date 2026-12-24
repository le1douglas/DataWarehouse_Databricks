-- the schema, not a list of tables: a new dataset needs nothing here
-- all of it here, none in the app's resources. the grant on the catalog needs manage on it
-- execute immediate: a grant takes no identifier()
-- one script, alone in its file: databricks cuts a file at each ;, a script's too
begin
    execute immediate
        'grant use catalog on catalog ' || :catalog || ' to `' || :webapps_principal || '`';

    execute immediate
        'grant use schema, select on schema ' || :schema_prefix || '_silver to `' || :webapps_principal || '`';

    execute immediate
        'grant use schema on schema ' || :schema_prefix || '_control to `' || :webapps_principal || '`';
    execute immediate
        'grant read volume on volume ' || :schema_prefix || '_control.webapps_tests to `' || :webapps_principal
        || '`';
end;
