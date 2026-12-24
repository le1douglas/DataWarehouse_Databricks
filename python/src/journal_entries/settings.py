"""No NiceGUI: core/ reads it."""

from dataclasses import dataclass

from _shared.core.lakebase.persistent_setting import PersistentSetting

TITLE = "Journal entries"


@dataclass(frozen=True)
class WalkSettings:
    """assigned_stage and room_time together, as no one column finds the rooms of every walk."""

    assigned_stage: str
    room_time: str
    benches: tuple[str, ...]
    # as the draft writes them
    spots: tuple[str, ...]


# a name not taken by another page of the app, as its route would be the same. renaming one renames its url and its
# table
WALKS = {
    "morning": WalkSettings(
        assigned_stage="flowering",
        room_time="morning",
        benches=("4",),
        spots=("drip_left", "drip_right", "drain_left", "drain_right"),
    ),
    "afternoon": WalkSettings(
        assigned_stage="flowering",
        room_time="afternoon",
        benches=("4",),
        spots=("drip_left", "drip_right", "drain_left", "drain_right"),
    ),
    "mother": WalkSettings(
        assigned_stage="mother",
        room_time="all_day",
        benches=("1", "2", "3", "4", "5", "6", "7", "8", "9", "10"),
        spots=("drip_left", "drain_left"),
    ),
}


USE_MOCK_PEN = PersistentSetting("use_mock_pen", False)

# True: to try out a check that fails on a test walk, such as one with an ml left empty
ALWAYS_ALLOW_REVIEW = PersistentSetting("always_allow_review", False)
