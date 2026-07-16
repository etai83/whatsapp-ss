import pytest
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from daemon.state import SyncState

def test_sync_state_initialization_with_missing_file(tmp_path):
    # Setup path to a non-existent file
    state_file = tmp_path / "daemon_state.json"
    assert not state_file.exists()

    state = SyncState(str(state_file))

    # Check default structure has been populated
    assert state.to_dict()["status"] == "never_run"
    assert state.high_water_mark is None
    assert state.to_dict()["errors"] == 0


def test_sync_state_initialization_with_invalid_json(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    state_file.write_text("invalid json content")

    state = SyncState(str(state_file))

    # Check fallback default structure has been loaded
    assert state.to_dict()["status"] == "never_run"
    assert state.high_water_mark is None
    assert state.to_dict()["errors"] == 0


def test_sync_state_initialization_with_valid_json(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    initial_data = {
        "status": "success",
        "errors": 2,
        "high_water_mark": "2023-10-27T12:00:00+00:00"
    }
    state_file.write_text(json.dumps(initial_data))

    state = SyncState(str(state_file))

    assert state.to_dict()["status"] == "success"
    assert state.to_dict()["errors"] == 2
    assert state.high_water_mark == datetime(2023, 10, 27, 12, 0, tzinfo=timezone.utc)


def test_save(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    state = SyncState(str(state_file))

    state.start_sync()  # Modifies state and saves
    assert state_file.exists()

    saved_data = json.loads(state_file.read_text())
    assert saved_data["status"] == "running"


def test_high_water_mark_parsing_formats(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    state = SyncState(str(state_file))

    # UTC standard isoformat with +00:00
    state._state["high_water_mark"] = "2023-10-27T12:00:00+00:00"
    assert state.high_water_mark == datetime(2023, 10, 27, 12, 0, tzinfo=timezone.utc)

    # UTC with 'Z' suffix
    state._state["high_water_mark"] = "2023-10-27T12:00:00Z"
    assert state.high_water_mark == datetime(2023, 10, 27, 12, 0, tzinfo=timezone.utc)

    # Naive timestamp should be loaded and treated as UTC timezone-aware
    state._state["high_water_mark"] = "2023-10-27T12:00:00"
    assert state.high_water_mark == datetime(2023, 10, 27, 12, 0, tzinfo=timezone.utc)

    # Non-UTC timezone offset
    state._state["high_water_mark"] = "2023-10-27T12:00:00+02:00"
    expected = datetime(2023, 10, 27, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    assert state.high_water_mark == expected

    # Invalid timestamp format should return None gracefully
    state._state["high_water_mark"] = "not-a-timestamp"
    assert state.high_water_mark is None


def test_update_high_water_mark(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    state = SyncState(str(state_file))

    # Starting with None
    assert state.high_water_mark is None

    # Update with naive datetime
    dt_naive = datetime(2023, 10, 27, 12, 0)
    state.update_high_water_mark(dt_naive)
    assert state.high_water_mark == datetime(2023, 10, 27, 12, 0, tzinfo=timezone.utc)

    # Update with an older datetime (should not overwrite)
    dt_older = datetime(2023, 10, 27, 11, 0, tzinfo=timezone.utc)
    state.update_high_water_mark(dt_older)
    assert state.high_water_mark == datetime(2023, 10, 27, 12, 0, tzinfo=timezone.utc)

    # Update with a newer datetime (should overwrite)
    dt_newer = datetime(2023, 10, 27, 13, 0, tzinfo=timezone.utc)
    state.update_high_water_mark(dt_newer)
    assert state.high_water_mark == datetime(2023, 10, 27, 13, 0, tzinfo=timezone.utc)


def test_start_sync(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    state = SyncState(str(state_file))

    state.start_sync()

    data = state.to_dict()
    assert data["status"] == "running"
    assert "last_sync_start" in data
    assert data["errors"] == 0
    assert data["messages_processed"] == 0
    assert data["media_downloaded"] == 0


def test_finish_sync_success(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    state = SyncState(str(state_file))

    state.finish_sync(
        messages_processed=10,
        media_downloaded=5,
        errors=0,
        duration_seconds=12.34,
        chroma_size_mb=1.5,
        last_error=None
    )

    data = state.to_dict()
    assert data["status"] == "success"
    assert data["messages_processed"] == 10
    assert data["media_downloaded"] == 5
    assert data["errors"] == 0
    assert data["duration_seconds"] == 12.3
    assert data["chroma_size_mb"] == 1.5
    assert data["last_error"] is None
    assert "last_sync" in data


def test_finish_sync_error(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    state = SyncState(str(state_file))

    state.finish_sync(
        messages_processed=3,
        media_downloaded=1,
        errors=2,
        duration_seconds=5.56,
        chroma_size_mb=0.8,
        last_error="Connection refused"
    )

    data = state.to_dict()
    assert data["status"] == "error"
    assert data["messages_processed"] == 3
    assert data["media_downloaded"] == 1
    assert data["errors"] == 2
    assert data["duration_seconds"] == 5.6
    assert data["chroma_size_mb"] == 0.8
    assert data["last_error"] == "Connection refused"


def test_increment_errors(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    state = SyncState(str(state_file))

    assert state.to_dict()["errors"] == 0
    state.increment_errors()
    assert state.to_dict()["errors"] == 1
    state.increment_errors()
    assert state.to_dict()["errors"] == 2
