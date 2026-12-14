# a load's state in words, state_description in dw_control.ctl_loads, for people
# - imported as utils.control.load_descriptions: the dags folder is on the python path
# - read from what audit's tests left: the ctl_failures views
# - only reads: utils.control.ctl_loads writes the description with its state
# - read_audit_results also gives the load's report its replaced_rows (utils.failures_feedback.failures_report): one
#   query for both
from databricks.sql.client import Connection

from utils.database import query, read_query

# the queries, in sql/ next to this file
_AUDIT_RESULTS = read_query(__file__, "audit_results")


def read_audit_results(connection: Connection, load_id: str) -> dict[str, int]:
    # what audit's tests found in the load, as counts (sql/audit_results.sql): warnings, tests, failing_rows,
    # file_failures, replaced_rows
    # - always one row: every count 0 when no test ran
    (found,) = query(connection, _AUDIT_RESULTS, {"load_id": load_id})
    return found


# each state's description: what reads its step's results, and the words it fills
# - published: what audit found, silver takes staging's rows unchanged
# - failed reads nothing: what broke is in the publish task's log
_DESCRIPTIONS = {
    "accepted": (read_audit_results, "Passed the data tests, {warnings} warnings"),
    "refused": (read_audit_results, "{tests} data tests failed on {failing_rows} rows, {file_failures} file failures"),
    "published": (read_audit_results, "Load published to silver, {replaced_rows} replaced older ones"),
    "failed": (None, "Publishing failed: check silver before sending the file again"),
}


def describe(connection: Connection, load_id: str, state: str) -> str | None:
    # the state in words, from what audit's tests left in the ctl_failures views
    # - none when the query finds nothing
    # - a query that breaks leaves no description, never an unwritten state
    read_results, words = _DESCRIPTIONS[state]
    if read_results is None:
        return words
    try:
        found = read_results(connection, load_id)
    except Exception as error:  # noqa: BLE001 - any failure only loses the description
        print(f"load {load_id}: no description for {state}: {error}")
        return None
    if found is None or None in found.values():
        return None
    # refused, yet no test failed: dbt broke before any test, the reason is in the audit task's log
    if state == "refused" and found["tests"] + found["file_failures"] == 0:
        return None
    return words.format(**found)
