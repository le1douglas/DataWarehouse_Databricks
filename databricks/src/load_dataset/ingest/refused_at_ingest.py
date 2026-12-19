# a file that cannot be a load: ctl_loads gets it as refused_at_ingest, bronze gets no rows
# - raised by looking the file up, parsing it or checking it (ingest_file, landing), its message the reason
# - not the refused state: that is a load that failed its data tests in audit
class RefusedAtIngest(Exception):
    pass
