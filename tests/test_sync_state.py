from datetime import datetime, timezone, timedelta
from daemon.state import SyncState


def test_sync_state_load_nonexistent(tmp_path):
    state_file = tmp_path / "nonexistent_state.json"
    state = SyncState(str(state_file))

    # State should not exist on disk initially
    assert not state_file.exists()

    # Should load defaults
    state_dict = state.to_dict()
    assert state_dict["status"] == "never_run"
    assert state_dict["messages_processed"] == 0
    assert state_dict["high_water_mark"] is None


def test_sync_state_load_corrupt(tmp_path):
    state_file = tmp_path / "corrupt_state.json"
    state_file.write_text("{invalid json")

    state = SyncState(str(state_file))
    # Should load defaults gracefully on JSON decode error
    state_dict = state.to_dict()
    assert state_dict["status"] == "never_run"
    assert state_dict["messages_processed"] == 0


def test_sync_state_update_high_water_mark_naive(tmp_path):
    state_file = tmp_path / "state.json"
    state = SyncState(str(state_file))

    # Update with timezone-naive timestamp
    naive_dt = datetime(2026, 5, 29, 12, 34, 56)
    state.update_high_water_mark(naive_dt)

    # Read the updated high_water_mark
    hwm = state.high_water_mark
    assert hwm is not None
    assert hwm.tzinfo == timezone.utc
    assert hwm.year == 2026
    assert hwm.month == 5
    assert hwm.day == 29
    assert hwm.hour == 12
    assert hwm.minute == 34
    assert hwm.second == 56


def test_sync_state_update_high_water_mark_aware_utc(tmp_path):
    state_file = tmp_path / "state.json"
    state = SyncState(str(state_file))

    # Update with timezone-aware (UTC) timestamp
    utc_dt = datetime(2026, 5, 29, 12, 34, 56, tzinfo=timezone.utc)
    state.update_high_water_mark(utc_dt)

    hwm = state.high_water_mark
    assert hwm == utc_dt


def test_sync_state_update_high_water_mark_aware_other_tz(tmp_path):
    state_file = tmp_path / "state.json"
    state = SyncState(str(state_file))

    # Update with timezone-aware (UTC+2) timestamp
    tz_offset = timezone(timedelta(hours=2))
    offset_dt = datetime(2026, 5, 29, 14, 34, 56, tzinfo=tz_offset)
    state.update_high_water_mark(offset_dt)

    # In SyncState.high_water_mark, it parses the ISO string:
    # 2026-05-29T14:34:56+02:00
    # and then does:
    # if dt.tzinfo is None:
    #     dt = dt.replace(tzinfo=timezone.utc)
    # Since fromisoformat on "2026-05-29T14:34:56+02:00" returns timezone-aware datetime with tzinfo=UTC+02:00,
    # it doesn't get replaced with timezone.utc, so it remains in timezone UTC+02:00.
    # When comparing datetime objects, timezone-aware datetimes with different tzinfo can be compared and are equal
    # if they represent the same point in time.
    hwm = state.high_water_mark
    assert hwm == offset_dt

    # Also assert they represent the exact same instant (12:34:56 UTC vs 14:34:56 UTC+2)
    expected_utc = datetime(2026, 5, 29, 12, 34, 56, tzinfo=timezone.utc)
    assert hwm == expected_utc


def test_sync_state_high_water_mark_comparison(tmp_path):
    state_file = tmp_path / "state.json"
    state = SyncState(str(state_file))

    # Initial state should be None
    assert state.high_water_mark is None

    # Update with older datetime
    dt_old = datetime(2026, 5, 29, 10, 0, 0, tzinfo=timezone.utc)
    state.update_high_water_mark(dt_old)
    assert state.high_water_mark == dt_old

    # Update with newer datetime
    dt_new = datetime(2026, 5, 29, 11, 0, 0, tzinfo=timezone.utc)
    state.update_high_water_mark(dt_new)
    assert state.high_water_mark == dt_new

    # Attempt update with older datetime again -> high water mark should NOT change
    state.update_high_water_mark(dt_old)
    assert state.high_water_mark == dt_new


def test_sync_state_high_water_mark_invalid_values(tmp_path):
    state_file = tmp_path / "state.json"
    state = SyncState(str(state_file))

    # Set high_water_mark to invalid non-ISO format manually
    state._state["high_water_mark"] = "not-a-timestamp"
    assert state.high_water_mark is None
