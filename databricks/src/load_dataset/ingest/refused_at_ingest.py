# a delivery that cannot be a load: ctl_loads gets it as refused_at_ingest, bronze gets no rows
# - raised by finding the delivery, reading it or checking it (ingest_delivery and its sources), its message the reason
# - content_hash: what arrived, when it was read before the refusal, such as a file that is not utf-8
# - not the refused state: that is a load that failed its data tests in audit
class RefusedAtIngest(Exception):
    def __init__(self, reason: str, content_hash: str | None = None) -> None:
        super().__init__(reason)
        self.content_hash = content_hash
