import time
from uuid import RFC_4122, UUID

from load_id import make_load_id


def test_make_load_id_is_a_uuid_v7_of_now():
    before = time.time_ns() // 1_000_000
    load_id = UUID(make_load_id())
    after = time.time_ns() // 1_000_000
    assert load_id.version == 7
    assert load_id.variant == RFC_4122
    assert before <= load_id.int >> 80 <= after


def test_make_load_id_sorts_by_time():
    first = make_load_id()
    time.sleep(0.002)
    assert first < make_load_id()


def test_make_load_id_is_new_each_time():
    assert len({make_load_id() for _ in range(1000)}) == 1000
