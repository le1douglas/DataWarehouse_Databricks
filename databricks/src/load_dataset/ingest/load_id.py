# the load_id: a uuid v7, time ordered. a load's rows sit together in bronze's files, so a read by load_id skips the
# rest
# - made here: serverless runs python 3.12, and uuid.uuid7 came with 3.14
import os
import time
from uuid import UUID


def make_load_id() -> str:
    # rfc 9562: 48 bits of unix time in milliseconds, then random bits, with the version and the variant in their places
    # - two in the same millisecond are in no order: one load runs at a time
    value = (time.time_ns() // 1_000_000) << 80 | int.from_bytes(os.urandom(10))
    value = value & ~(0xF << 76) | 0x7 << 76
    value = value & ~(0x3 << 62) | 0x2 << 62
    return str(UUID(int=value))
