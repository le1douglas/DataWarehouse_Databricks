# Reminders

Unfinished business. The user parks these deliberately: mention the relevant one when work gets near it, do not start it unprompted.

## With the release v2.6.0

Prod starts again from empty (owner, 2026-12-27): its tables are `v2.5.0`'s, and nothing changes a table that exists (`create table if not exists`). Once prod runs `v2.6.0`, delete this section and the `do` block of `create_webapps_tables.sql`.

- **Before approving the deploy, the owner's, in the SQL editor:** drop every table and view of prod. The schemas, the volumes and their grants stay. The deploy makes the tables again, and its column check (`.github/scripts/check_table_columns.py`) refuses it until then.

  ```sql
  begin
      for relation as
          select table_schema, table_name, if(table_type = 'VIEW', 'view', 'table') as kind
          from prod.information_schema.tables
          where startswith(table_schema, 'prod_')
          order by kind desc, table_schema, table_name
      do
          execute immediate
              'drop ' || relation.kind || ' if exists prod.`' || relation.table_schema || '`.`' || relation.table_name || '`';
      end for;
  end;
  ```

- **The drafts' tables in Lakebase** are `setup_warehouse`'s, as only prod's service principal owns them: the `do` block drops those that still have the column `day`, with their rows.

## The owner's

- **The test with the real pen, in prod:** a morning, an afternoon and a mother walk (rooms 0.14 and 0.15), and the plants batches' file loaded. Until that file is loaded, prod's facts have no `pp_number`.
- **Secrets expire:** `prod`'s (GitHub's environment `prod`), `analytics`' (`docker/.env`, the DSN, Power BI) and `dev`'s (`docker/.env`, GitHub's environment `dev`), each after two years at most, one from 2027-03-15. Databricks also deletes a secret unused for 90 days. Nothing warns of either.
- **The reports in `analytics/` are public:** each commit publishes the rows of their last refresh.
- **No backup strategy** for prod's catalog and its Lakebase project.

## To decide

- **What a failed publish leaves in silver:** `publish` builds silver first, then gold. When a gold model fails after silver succeeded, the load is `failed` in `ctl_loads`, but its rows stay in silver, and may have replaced older ones, while gold holds the old state. Silver has no `load_id`, so those rows cannot be told apart. Either silver may keep them and the next publish brings gold up to date, or a failed publish must leave silver as it was.
- **A value that cannot be cast passes as null where null is allowed:** `cast_select` makes `.`, `３` or `abc` null, so an optional column takes it as nothing typed, without a word, while bronze keeps the text. The GroSens web app refuses them at the keystroke; a csv a person writes is not covered. To do, once for every dataset: refuse a value the source sent (not empty, not `n.a`) that the cast made null, with its `row_id`.

## Known gaps

- **Replaying a load from bronze:** bronze keeps every load, but no supported path publishes one again. Sending the content again is refused at ingest (sha256) unless the load allows overwrites. The same path would rebuild a lost silver, which has `full_refresh` off: every `published` load, in order. To build: a job that takes an existing `load_id`, skips `ingest`, runs `audit` and `publish`, and records the outcome. Open: `ctl_loads` holds one row per state of a load, so one `published`.
- **A load left open is silent:** an outage between a dbt task and `record_outcome` leaves it `landed`. Only the same content sent again is refused, until a person adds a `failed` or `refused` row to `ctl_loads`.
- **A connection blip refuses a good delivery:** `audit` has no retries, so any dbt error refuses the load. A possible fix: retries on `audit` only.
- **Journal entries' row count is written by hand:** the `40` in `stg_journal_entries.yml` does not follow `seed_rooms.csv`, as GroSens' does. A change of the rooms fails every Submit until the yml follows.
- **Absolute position tests are weak:** they check that each `absolute_position` exists, not that each one expected is there exactly once.
- **`is_working`** in `ref_devices` is informational: a device marked false still passes the relationship test.
- **Observability:** a failure names its row only when its test returns whole rows, so every data test is an Elementary `_with_context` test, `dbt_utils.accepted_range` or one of ours. A plain test, such as dbt's own, returns only the value, and its failure shows on the draft as a whole. Find a way to use any test as it ships.
- **Undocumented behavior the project relies on, to check at an upgrade:** dbt v2's sign-in with a `client_secret` (`dbt debug --connection` first), dbt v2 in Databricks' dbt task, and the names of `read_files`' errors, by which `ingest` tells a bad file from a failed run.
- **Locks move only by hand:** nothing proposes a newer version of a package, or of the base and uv images' digests, and the locks have no hashes.

## Later

- **Test suite for the pipeline, end to end.** pytest covers the Python only; a load's outcomes are checked by hand. The scenarios: accepted, refused, a good load after a refused one, the same file again, a walk submitted again the same day, an empty warehouse after `reset_database`, a failed publish, a load left open by an outage. With it, **the test helpers**, which live in the scratchpad and are lost with it: a script that writes the test files from one good file, one bad value per rule, and a loop that runs each load and waits for it.
- **Source 2 and 3:** Excel, and a source that is not ours, such as an API. Source 3 has nobody to correct it: refuse the delivery, fix staging's code, then judge again what bronze holds, which needs the replay above. Setting bad rows aside, or keeping them flagged, is only worth it for a dataset where late is worse than incomplete.
- **Date parsing is a regex per column** in `stg_plants_batches.sql`: a macro or a library once a second dataset or format needs it.
- **A faster check at Submit:** a stopped SQL warehouse adds about 6 s. The review page could wake it as it opens, for some quota.
- **An edit between Submit's check and `ingest`** is judged only by the load. Submit could pass on the hash of the rows it checked, for `ingest` to refuse others.
- **`experiments`**, a later layer, is postponed.
