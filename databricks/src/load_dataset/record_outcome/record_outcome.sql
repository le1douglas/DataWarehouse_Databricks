-- how the load ended: its states after landed, appended to ctl_loads with their descriptions in words
-- - run by the task record_outcome, after audit and publish whatever their outcome (load_dataset.job.yml)
-- - :schema_prefix: the catalog and the start of its schemas' names, dev.dev. :load_id: the job's run id
-- - :audit_state, :publish_state: the tasks' result_state, success or not (success, failed, upstream_failed, excluded,
--   canceled, timedout, ...)
--   - audit did not succeed: refused
--   - audit succeeded: accepted, then published or failed, as publish ended
-- - each state written only when the load is in the state before it, one insert after the other: a retry writes
--   nothing twice, and a load that never landed (refused_at_ingest, or ingest broke before) gets nothing
-- - two inserts may share a recorded_at: ctl_loads__current breaks the tie by the state's order
-- - no transaction: one load runs at a time, and only its own run writes its states
-- - one script, alone in its file: databricks cuts a file of several statements at each ;, a script's too
begin
    declare accepted_description string;
    declare refused_description string;
    declare published_description string;
    declare failed_description string;
    declare current_state string;

    -- the states in words, from what audit's tests left in the ctl_failures views, for people
    -- - a query that breaks leaves no description, never an unwritten state
    begin
        declare exit handler for sqlexception begin end;

        set (accepted_description, refused_description, published_description, failed_description) = (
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
                'Passed the data tests, ' || count_warnings.warnings || ' warnings',
                case
                    when :audit_state = 'canceled' then 'The data tests were canceled: send the file again'
                    when :audit_state = 'timedout' then 'The data tests timed out: send the file again'
                    when count_rows.tests + count_file_failures.file_failures > 0
                        then
                            count_rows.tests || ' data tests failed on ' || count_rows.failing_rows || ' rows, '
                            || count_file_failures.file_failures || ' file failures'
                    -- refused, yet no test failed: dbt broke before any test, the reason is in the audit task's log
                end,
                'Load published to silver, ' || count_rows.replaced_rows || ' replaced older ones',
                -- what broke is in the publish task's log
                case
                    when :publish_state = 'canceled'
                        then 'Publishing was canceled: check silver before sending the file again'
                    when :publish_state = 'timedout'
                        then 'Publishing timed out: check silver before sending the file again'
                    else 'Publishing failed: check silver before sending the file again'
                end
            from count_warnings
            cross join count_rows
            cross join count_file_failures
        );
    end;

    if :audit_state = 'success' then
        -- dataset, uri and content_hash: copied from the current row, here and below
        insert into identifier(:schema_prefix || '_control.ctl_loads')
            (load_id, dataset, state, recorded_at, uri, content_hash, state_description)
        select
            ctl_loads__current.load_id,
            ctl_loads__current.dataset,
            'accepted',
            current_timestamp(),
            ctl_loads__current.uri,
            ctl_loads__current.content_hash,
            accepted_description
        from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
        where
            ctl_loads__current.load_id = :load_id
            and ctl_loads__current.state = 'landed';

        insert into identifier(:schema_prefix || '_control.ctl_loads')
            (load_id, dataset, state, recorded_at, uri, content_hash, state_description)
        select
            ctl_loads__current.load_id,
            ctl_loads__current.dataset,
            if(:publish_state = 'success', 'published', 'failed'),
            current_timestamp(),
            ctl_loads__current.uri,
            ctl_loads__current.content_hash,
            if(:publish_state = 'success', published_description, failed_description)
        from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
        where
            ctl_loads__current.load_id = :load_id
            and ctl_loads__current.state = 'accepted';
    else
        insert into identifier(:schema_prefix || '_control.ctl_loads')
            (load_id, dataset, state, recorded_at, uri, content_hash, state_description)
        select
            ctl_loads__current.load_id,
            ctl_loads__current.dataset,
            'refused',
            current_timestamp(),
            ctl_loads__current.uri,
            ctl_loads__current.content_hash,
            refused_description
        from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
        where
            ctl_loads__current.load_id = :load_id
            and ctl_loads__current.state = 'landed';
    end if;

    set current_state = (
        select ctl_loads__current.state
        from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
        where ctl_loads__current.load_id = :load_id
    );

    -- audit succeeded, so ingest landed the load: it ends published or failed, or it is a bug, and fails the task
    -- - audit did not succeed: the load may never have landed, nothing to check
    if :audit_state = 'success' and not current_state <=> if(:publish_state = 'success', 'published', 'failed') then
        select raise_error(
            'load ' || :load_id || ': in ' || coalesce(current_state, 'no state') || ' after audit ' || :audit_state
            || ' and publish ' || :publish_state
        );
    end if;

    -- the task's output, for whoever looks at the run
    select
        :load_id as load_id,
        :audit_state as audit_state,
        :publish_state as publish_state,
        current_state;
end;
