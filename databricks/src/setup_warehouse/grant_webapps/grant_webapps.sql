-- everything the web apps' own service principal may use in the catalog: the landing volumes of the datasets a web app
-- writes, and the rooms, ref_rooms. nothing else of silver, and nothing of the other schemas
-- - all of it here, none in the app's resources (databricks/resources/webapps.app.yml): they take no view, and a volume
--   there is granted only if no wider grant, such as account users', covers it at that moment
-- - a dataset with a new web app adds its volume here
-- - after the setup build, which makes the view: a view dropped and made again has lost its grant
-- - the grant on the catalog needs manage on it, which the pipeline's service principal has (databricks/README.md)
-- - the parameters. catalog: dev or prod. schema_prefix: the catalog and the start of its schemas' names, dev.dev or
--   prod.prod. webapps_principal: the application id of the app's service principal
-- - execute immediate: a grant takes no identifier(). safe to run again
-- - one script, alone in its file: databricks cuts a file of several statements at each ;, a script's too
begin
    execute immediate
        'grant use catalog on catalog ' || :catalog || ' to `' || :webapps_principal || '`';

    execute immediate
        'grant use schema on schema ' || :schema_prefix || '_landing to `' || :webapps_principal || '`';
    execute immediate
        'grant read volume, write volume on volume ' || :schema_prefix || '_landing.journal_entries to `'
        || :webapps_principal || '`';
    execute immediate
        'grant read volume, write volume on volume ' || :schema_prefix || '_landing.grosens_readings to `'
        || :webapps_principal || '`';

    execute immediate
        'grant use schema on schema ' || :schema_prefix || '_silver to `' || :webapps_principal || '`';
    execute immediate
        'grant select on view ' || :schema_prefix || '_silver.ref_rooms to `' || :webapps_principal || '`';
end;
