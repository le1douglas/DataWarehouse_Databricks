"""What differs per site and setup for the grosens_readings web app, not with the code: changed here, without touching
any logic. What every web app shares is in python/src/_shared/settings.py."""

# the app's name for people: at /, in its page's title and the browser tab
TITLE = "GroSens readings"

# the rooms of the draft: every room of ref_rooms (seed_rooms.csv) with this assigned_stage, in seed_rooms' order
# (_shared/core/warehouse/rooms/rooms.py)
# - staging's row count test reads the same rooms: 2 rows per room
ROOM_STAGE = "flowering"
