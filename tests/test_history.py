import pytest
import json
from fastapi.testclient import TestClient

from app.main import app
from app.lib import config as app_config
from app.lib import auth as app_auth
from app.api import history as app_history
from app.lib.demo_data import DEMO_HISTORY


@pytest.fixture(autouse=True)
def setup_history_test(tmp_path, monkeypatch):
    # Backup original settings
    orig_settings = app_config._settings

    # Create temporary clean settings
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345",
    )
    app_config._settings = test_settings

    # Mock HISTORY_FILE to point to a file inside tmp_path
    temp_history_file = tmp_path / "search_history.json"
    monkeypatch.setattr(app_history, "HISTORY_FILE", temp_history_file)

    yield temp_history_file

    # Restore original settings
    app_config._settings = orig_settings


def test_get_history_demo_mode():
    # 1. Enable demo mode
    app_config.get_settings().demo_mode = True

    client = TestClient(app)
    # Demo mode does not require auth cookies
    response = client.get("/api/history")
    assert response.status_code == 200
    data = response.json()
    assert "history" in data
    assert data["history"] == DEMO_HISTORY


def test_get_history_empty_normal_mode(setup_history_test):
    # 1. Ensure demo mode is False
    app_config.get_settings().demo_mode = False

    # 2. Setup auth
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    # 3. Request history (file does not exist yet)
    response = client.get("/api/history")
    assert response.status_code == 200
    data = response.json()
    assert data == {"history": []}


def test_get_history_with_records_and_limit(setup_history_test):
    # 1. Ensure demo mode is False
    app_config.get_settings().demo_mode = False

    # 2. Setup auth
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    # 3. Create some dummy history records
    dummy_history = [
        {"id": f"h{i}", "query": f"query {i}", "type": "text", "result_count": i}
        for i in range(10)
    ]
    setup_history_test.write_text(json.dumps(dummy_history))

    # 4. Request history with no limit (default should be up to 50)
    response = client.get("/api/history")
    assert response.status_code == 200
    data = response.json()
    assert len(data["history"]) == 10
    assert data["history"] == dummy_history

    # 5. Request history with limit = 3
    response = client.get("/api/history?limit=3")
    assert response.status_code == 200
    data = response.json()
    assert len(data["history"]) == 3
    assert data["history"] == dummy_history[:3]


def test_clear_history_demo_mode():
    # 1. Enable demo mode
    app_config.get_settings().demo_mode = True

    client = TestClient(app)
    # Demo mode does not require auth cookies
    response = client.delete("/api/history")
    assert response.status_code == 200
    data = response.json()
    assert data == {"success": True}


def test_clear_history_normal_mode(setup_history_test):
    # 1. Ensure demo mode is False
    app_config.get_settings().demo_mode = False

    # 2. Setup auth
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    # 3. Write some records
    dummy_history = [{"id": "h1", "query": "hello"}]
    setup_history_test.write_text(json.dumps(dummy_history))
    assert setup_history_test.exists()

    # 4. Clear history (file exists)
    response = client.delete("/api/history")
    assert response.status_code == 200
    assert response.json() == {"success": True}
    assert not setup_history_test.exists()

    # 5. Clear history again (file does not exist)
    response = client.delete("/api/history")
    assert response.status_code == 200
    assert response.json() == {"success": True}


def test_delete_history_item_demo_mode():
    # 1. Enable demo mode
    app_config.get_settings().demo_mode = True

    client = TestClient(app)
    # Demo mode does not require auth cookies
    response = client.delete("/api/history/h1")
    assert response.status_code == 200
    data = response.json()
    assert data == {"success": True}


def test_delete_history_item_normal_mode(setup_history_test):
    # 1. Ensure demo mode is False
    app_config.get_settings().demo_mode = False

    # 2. Setup auth
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    # 3. Write some records
    dummy_history = [
        {"id": "h1", "query": "hello"},
        {"id": "h2", "query": "world"},
        {"id": "h3", "query": "test"},
    ]
    setup_history_test.write_text(json.dumps(dummy_history))

    # 4. Delete h2
    response = client.delete("/api/history/h2")
    assert response.status_code == 200
    assert response.json() == {"success": True}

    # 5. Verify file contents only contain h1 and h3
    file_content = json.loads(setup_history_test.read_text())
    assert file_content == [
        {"id": "h1", "query": "hello"},
        {"id": "h3", "query": "test"},
    ]

    # 6. Delete a non-existent item h4 (should not throw, and should return success)
    response = client.delete("/api/history/h4")
    assert response.status_code == 200
    assert response.json() == {"success": True}
    assert json.loads(setup_history_test.read_text()) == [
        {"id": "h1", "query": "hello"},
        {"id": "h3", "query": "test"},
    ]


def test_delete_history_item_file_not_exists_normal_mode(setup_history_test):
    # 1. Ensure demo mode is False
    app_config.get_settings().demo_mode = False

    # 2. Setup auth
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    # 3. Verify file doesn't exist
    assert not setup_history_test.exists()

    # 4. Delete h1 (should return success and not fail)
    response = client.delete("/api/history/h1")
    assert response.status_code == 200
    assert response.json() == {"success": True}


def test_endpoints_require_auth_when_not_demo(setup_history_test):
    # 1. Ensure demo mode is False
    app_config.get_settings().demo_mode = False

    client = TestClient(app)

    # 2. GET /api/history (no session cookie) -> 401
    response = client.get("/api/history")
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"

    # 3. DELETE /api/history (no session cookie) -> 401
    response = client.delete("/api/history")
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"

    # 4. DELETE /api/history/item_id (no session cookie) -> 401
    response = client.delete("/api/history/h1")
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"
