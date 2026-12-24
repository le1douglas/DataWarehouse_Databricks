-- each state is written only when the load is in the one before: a retry writes nothing twice
-- two inserts may share a recorded_at: ctl_loads__current breaks the tie by the state's order
-- one script, alone in its file: databricks cuts a file at each ;, a script's too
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

    -- after a successful audit the load ends published or failed: anything else is a bug
    if :audit_state = 'success' and not current_state <=> final_state then
        select raise_error(
            'load ' || :load_id || ': in ' || coalesce(current_state, 'no state') || ' after audit ' || :audit_state
            || ' and publish ' || :publish_state
        );
    end if;

    -- shown in the run's output
    select
        :load_id as load_id,
        :audit_state as audit_state,
        :publish_state as publish_state,
        current_state;
end;
