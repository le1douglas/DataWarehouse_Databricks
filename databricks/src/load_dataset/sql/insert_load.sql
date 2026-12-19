-- the load's first row, landed or refused_at_ingest
insert into identifier(:schema_prefix || '_control.ctl_loads') (load_id, dataset, state, recorded_at, uri, content_hash, state_description)
values (:load_id, :dataset, :state, current_timestamp(), :uri, :content_hash, :state_description)
