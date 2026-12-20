from staging_lineage import get_staging_lineage

# a staging view as databricks keeps it: in parentheses, with its comments, a raw string and a select *
VIEW_TEXT = r"""(
    -- the readings, typed
with
select_load as (
    select *
    from `dev`.`dev_bronze`.`brnz_readings`
    where load_id = '01a29040-0983-72b7-ba2a-8de42d43600f'
),

derive as (
    select
        row_id,
        nullif(date_time, '') as date_time,
        left(date_time, 10) as local_date,
        concat_ws('-', room, bench) as position,
        regexp_replace(room, r'^R(\d)$', '$1') as room,
        'fixed' as made_up
    from select_load
)

select
    row_id
    , case when `date_time` rlike r'^\d{4}' then try_cast(`date_time` as timestamp) end as `date_time`
    , try_cast(`local_date` as date) as `local_date`
    , `position`
    , `room`
    , `made_up`
from derive
  )"""

FILE_COLUMNS = ["date_time", "room", "bench", "ml"]


def test_get_staging_lineage():
    assert get_staging_lineage(VIEW_TEXT, ["row_id", "load_id", *FILE_COLUMNS], FILE_COLUMNS) == {
        "row_id": [],
        "date_time": ["date_time"],
        "local_date": ["date_time"],
        "position": ["room", "bench"],
        "room": ["room"],
        "made_up": [],
    }
