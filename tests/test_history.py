import pytest
import json
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.lib import config as app_config
from app.lib import auth as app_auth
from app.api.history import HISTORY_FILE


@pytest.fixture(autouse=True)
def clean_history_file():
    # Back up existing history file
    backup = None
    if HISTORY_FILE.exists():
        backup = Path("./search_history.json.bak")
        HISTORY_FILE.rename(backup)

    yield

    # Restore history file
    if HISTORY_FILE.exists():
        HISTORY_FILE.unlink()
    if backup and backup.exists():
        backup.rename(HISTORY_FILE)


def test_history_endpoints():
    # Set DEMO_MODE = False
    orig_settings = app_config._settings
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345"
    )
    app_config._settings = test_settings

    try:
        # Create some initial history data
        initial_history = [
            {"id": "h1", "query": "first query", "type": "text"},
            {"id": "h2", "query": "second query", "type": "text"},
            {"id": "h3", "query": "third query", "type": "text"}
        ]
        HISTORY_FILE.write_text(json.dumps(initial_history, indent=2), encoding="utf-8")

        session_token = app_auth.create_session_token()
        client = TestClient(app)
        client.cookies.set("al_session", session_token)

        # 1. Test GET history
        response = client.get("/api/history?limit=2")
        assert response.status_code == 200
        data = response.json()
        assert "history" in data
        assert len(data["history"]) == 2
        assert data["history"][0]["id"] == "h1"
        assert data["history"][1]["id"] == "h2"

        # 2. Test DELETE item
        response = client.delete("/api/history/h2")
        assert response.status_code == 200
        assert response.json() == {"success": True}

        # Verify item is deleted
        response = client.get("/api/history")
        assert response.status_code == 200
        data = response.json()
        assert len(data["history"]) == 2
        assert [h["id"] for h in data["history"]] == ["h1", "h3"]

        # 3. Test clear history
        response = client.delete("/api/history")
        assert response.status_code == 200
        assert response.json() == {"success": True}

        # Verify history is empty
        response = client.get("/api/history")
        assert response.status_code == 200
        assert response.json() == {"history": []}

    finally:
        app_config._settings = orig_settings
