-- the growing rooms, in the order they are walked
-- - ref_rooms without a schema: the caller names it, silver's (databricks_api.query)
-- - the columns are never null: ref_rooms' tests
select
    room,
    room_time,
    assigned_stage
from ref_rooms
order by record_index
