-- how the load ended: its states after landed, appended to ctl_loads
-- - which tests refused a load, or what broke its publish, is in the audit or publish task's log
-- - run by the task record_outcome, after audit and publish whatever their outcome (load_dataset.job.yml)
-- - :schema_prefix: the catalog and the start of its schemas' names, dev.dev. :load_id: the job's run id
-- - :audit_state, :publish_state: the tasks' result_state, success or not (success, failed, upstream_failed, excluded,
--   canceled, timedout, ...)
--   - audit did not succeed: refused
--   - audit succeeded: accepted, then published or failed, as publish ended
-- - the steps, in order, each a state and the one before it: each state written only when the load is in the one
--   before, by one insert per step. a retry writes nothing twice, a load that never landed (refused_at_ingest, or
--   ingest broke before) gets nothing, and a refused load is not in accepted, so its second step writes nothing
-- - two inserts may share a recorded_at: ctl_loads__current breaks the tie by the state's order
-- - no transaction: one load runs at a time, and only its own run writes its states
-- - one script, alone in its file: databricks cuts a file of several statements at each ;, a script's too
begin
    declare current_state string;
    declare final_state string default if(
        :audit_state = 'success', if(:publish_state = 'success', 'published', 'failed'), 'refused'
    );

    for step as
        select
            steps.step_order,
            steps.state_before,
            steps.state
        from values
            (1, 'landed', if(:audit_state = 'success', 'accepted', 'refused')),
            (2, 'accepted', if(:publish_state = 'success', 'published', 'failed'))
            as steps (step_order, state_before, state)
        order by steps.step_order
    do
        -- dataset, uri and content_hash: copied from the current row
        insert into identifier(:schema_prefix || '_control.ctl_loads')
            (load_id, dataset, state, recorded_at, uri, content_hash)
        select
            ctl_loads__current.load_id,
            ctl_loads__current.dataset,
            step.state,
            current_timestamp(),
            ctl_loads__current.uri,
            ctl_loads__current.content_hash
        from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
        where
            ctl_loads__current.load_id = :load_id
            and ctl_loads__current.state = step.state_before;
    end for;

    set current_state = (
        select ctl_loads__current.state
        from identifier(:schema_prefix || '_control.ctl_loads__current') as ctl_loads__current
        where ctl_loads__current.load_id = :load_id
    );

    -- audit succeeded, so ingest landed the load: it ends published or failed, or it is a bug, and fails the task
    -- - audit did not succeed: the load may never have landed, nothing to check
    if :audit_state = 'success' and not current_state <=> final_state then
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
