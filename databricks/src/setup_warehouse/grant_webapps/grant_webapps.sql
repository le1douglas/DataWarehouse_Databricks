-- everything the web apps' own service principal may use in the catalog: the rooms, ref_rooms, and a load's state and
-- failures, the views of control it reads by load_id. nothing else of silver or control, nothing of the other schemas
-- - read volume on staging_lineage: ctl_failures__rows reads dbt's lineage file there, and a view's owner's rights do
--   not reach a volume (probed in dev, 2026-12-22)
-- - all of it here, none in the app's resources (databricks/resources/webapps.app.yml): they take no view
-- - no landing volume: a web app's Submit writes no file, its load reads the walk's table in the web apps' database
-- - after the setup build, which makes the view: a view dropped and made again has lost its grant
-- - the grant on the catalog needs manage on it, which the pipeline's service principal has (databricks/README.md)
-- - the parameters. catalog: dev or prod. schema_prefix: the catalog and the start of its schemas' names, dev.dev or
--   prod.prod. webapps_principal: the application id of the app's service principal
-- - execute immediate: a grant takes no identifier(). safe to run again: a grant given again changes nothing
-- - one script, alone in its file: databricks cuts a file of several statements at each ;, a script's too
begin
    execute immediate
        'grant use catalog on catalog ' || :catalog || ' to `' || :webapps_principal || '`';

    execute immediate
        'grant use schema on schema ' || :schema_prefix || '_silver to `' || :webapps_principal || '`';
    execute immediate
        'grant select on view ' || :schema_prefix || '_silver.ref_rooms to `' || :webapps_principal || '`';

    execute immediate
        'grant use schema on schema ' || :schema_prefix || '_control to `' || :webapps_principal || '`';
    execute immediate
        'grant select on view ' || :schema_prefix || '_control.ctl_loads__current to `' || :webapps_principal || '`';
    execute immediate
        'grant select on view ' || :schema_prefix || '_control.ctl_failures__load to `' || :webapps_principal || '`';
    execute immediate
        'grant select on view ' || :schema_prefix || '_control.ctl_failures__rows to `' || :webapps_principal || '`';
    execute immediate
        'grant read volume on volume ' || :schema_prefix || '_control.staging_lineage to `' || :webapps_principal
        || '`';
end;
