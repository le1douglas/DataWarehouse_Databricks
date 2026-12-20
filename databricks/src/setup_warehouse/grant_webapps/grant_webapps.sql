-- what the web apps' own service principal reads in the warehouse: the rooms, ref_rooms, and nothing else of silver
-- - here, not in the app's resources (databricks/resources/webapps.app.yml), which take no view
-- - after the setup build, which makes the view: a view dropped and made again has lost its grant
-- - the parameters. schema_prefix: the catalog and the start of its schemas' names, dev.dev or prod.prod.
--   webapps_principal: the application id of the app's service principal
-- - execute immediate: a grant takes no identifier(). safe to run again
-- - one script, alone in its file: databricks cuts a file of several statements at each ;, a script's too
begin
    execute immediate
        'grant use schema on schema ' || :schema_prefix || '_silver to `' || :webapps_principal || '`';
    execute immediate
        'grant select on view ' || :schema_prefix || '_silver.ref_rooms to `' || :webapps_principal || '`';
end;
