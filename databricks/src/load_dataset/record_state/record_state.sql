-- a state of a load, appended to ctl_loads with its description in words: accepted, refused, published or failed
-- - run by four tasks, record_<state>, each on the outcome of the step before it (load_dataset.job.yml)
-- - :schema_prefix: the catalog and the start of its schemas' names, dev.dev. :load_id: ingest's. :state: one of the four
-- - written only when the load is in the state before it, so a retry writes nothing twice
--   - refused and failed find nothing to end when an earlier step ended the load, or never landed it: no error
--   - accepted and published follow a step that succeeded: the load not in state after it is a bug, and fails the task
-- - no transaction: one load runs at a time, and only its own run writes its states
-- - one script, alone in its file: databricks cuts a file of several statements at each ;, a script's too
begin
    declare previous_state string default
        case :state
            when 'accepted' then 'landed'
            when 'refused' then 'landed'
            when 'published' then 'accepted'
            when 'failed' then 'accepted'
        end;
    declare description string;
    declare current_state string;

    -- the state in words, from what audit's tests left in the ctl_failures views, for people
    -- - a query that breaks leaves no description, never an unwritten state
    begin
        declare exit handler for sqlexception begin end;

        set description = (
            with
            -- audit's tests are those of stg_<dataset>. publish runs with the same load_id, on silver and gold
            audit_rows as (
                select
                    ctl_failures__rows.test_name,
                    ctl_failures__rows.field,
                    ctl_failures__rows.row_id,
                    ctl_failures__rows.test_status
                from identifier(:schema_prefix || '_control.ctl_failures__rows') as ctl_failures__rows
                where
                    ctl_failures__rows.load_id = :load_id
                    and ctl_failures__rows.model = 'stg_' || ctl_failures__rows.dataset
            ),

            audit_load as (
                select
                    ctl_failures__load.test_name,
                    ctl_failures__load.field,
                    ctl_failures__load.test_status
                from identifier(:schema_prefix || '_control.ctl_failures__load') as ctl_failures__load
                where
                    ctl_failures__load.load_id = :load_id
                    and ctl_failures__load.model = 'stg_' || ctl_failures__load.dataset
            ),

            -- the tests that warned, each once
            warned_tests as (
                select
                    audit_rows.test_name,
                    audit_rows.field
                from audit_rows
                where audit_rows.test_status = 'warn'
                union
                select
                    audit_load.test_name,
                    audit_load.field
                from audit_load
                where audit_load.test_status = 'warn'
            ),

            count_warnings as (
                select count(*) as warnings
                from warned_tests
            ),

            -- - tests and failing_rows: a test by its name and field, in a struct, so one without a field counts too
            -- - replaced_rows: the load's rows that replace a silver row with the same unique_key
            count_rows as (
                select
                    count(distinct struct(audit_rows.test_name, audit_rows.field))
                        filter (where audit_rows.test_status = 'fail') as tests,
                    count(distinct audit_rows.row_id)
                        filter (where audit_rows.test_status = 'fail') as failing_rows,
                    count(distinct audit_rows.row_id)
                        filter (where audit_rows.test_name = 'warn_overwritten_rows') as replaced_rows
                from audit_rows
            ),

            -- a test of the load as a whole that did not pass, or could not run
            count_file_failures as (
                select count(*) as file_failures
                from audit_load
                where audit_load.test_status != 'warn'
            )

            select
                case
                    when :state = 'accepted'
                        then 'Passed the data tests, ' || count_warnings.warnings || ' warnings'
                    -- refused, yet no test failed: dbt broke before any test, the reason is in the audit task's log
                    when :state = 'refused' and count_rows.tests + count_file_failures.file_failures > 0
                        then
                            count_rows.tests || ' data tests failed on ' || count_rows.failing_rows || ' rows, '
                            || count_file_failures.file_failures || ' file failures'
                    when :state = 'published'
                        then 'Load published to silver, ' || count_rows.replaced_rows || ' replaced older ones'
                    -- what broke is in the publish task's log
                    when :state = 'failed'
                        then 'Publishing failed: check silver before sending the file again'
                end
            from count_warnings
            cross join count_rows
            cross join count_file_failures
        );
    end;

    -- dataset, uri and content_hash: copied from the current row
    insert into identifier(:schema_prefix || '_control.ctl_loads')
        (load_id, dataset, state, recorded_at, uri, content_hash, state_description)
    select
        ctl_loads__current.load_id,
        ctl_loads__current.dataset,
        :state,
        current_timestamp(),
        ctl_loads__current.uri,
        ctl_loads__current.content_hash,
        description
    from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
    where
        ctl_loads__current.load_id = :load_id
        and ctl_loads__current.state = previous_state;

    set current_state = (
        select ctl_loads__current.state
        from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
        where ctl_loads__current.load_id = :load_id
    );

    if :state in ('accepted', 'published') and not current_state <=> :state then
        select raise_error(
            'load ' || :load_id || ': in ' || coalesce(current_state, 'no state') || ' after recording ' || :state
        );
    end if;

    -- the task's output, for whoever looks at the run
    select
        :load_id as load_id,
        :state as state_to_record,
        current_state,
        description;
end;
