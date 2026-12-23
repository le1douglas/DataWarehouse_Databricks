-- everything the web apps' own service principal may use in the catalog: the rooms, and what checking a draft at
-- Submit reads. nothing of control's tables or views, nothing of bronze, gold or the other schemas
-- - select on silver: ref_rooms, which a web app makes its draft with, and the tables a check compares a draft with,
--   such as slvr_<dataset> for the rows it would replace. the schema, not a list: a new dataset needs nothing here
-- - read volume on webapps_tests: the checks' manifest and staging's lineage, which the web apps read as they start
--   (resources/setup_warehouse.job.yml)
-- - not the web apps' catalog webapps_<catalog>, which a check reads the draft from: the owner's, granted by the owner
--   (databricks/README.md), as the pipeline's service principal has no manage on it
-- - all of it here, none in the app's resources (databricks/resources/webapps.app.yml)
-- - no landing volume: a web app's Submit writes no file, its load reads the draft's table in the web apps' database
-- - the grant on the catalog needs manage on it, which the pipeline's service principal has (databricks/README.md)
-- - the parameters. catalog: dev or prod. schema_prefix: the catalog and the start of its schemas' names, dev.dev or
--   prod.prod. webapps_principal: the application id of the app's service principal
-- - execute immediate: a grant takes no identifier(). safe to run again: a grant given again changes nothing
-- - one script, alone in its file: databricks cuts a file of several statements at each ;, a script's too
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
