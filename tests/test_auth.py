import pytest
import json
from fastapi.testclient import TestClient

from app.main import app
from app.lib import config as app_config
from app.lib import auth as app_auth
from app.api import auth as api_auth


@pytest.fixture
def setup_auth_test(tmp_path, monkeypatch):
    # 1. Mock SETTINGS_FILE in app/api/auth.py to a safe tmp path
    tmp_settings_file = tmp_path / "settings.json"
    monkeypatch.setattr(api_auth, "SETTINGS_FILE", tmp_settings_file)

    # 2. Backup original Settings
    orig_settings = app_config._settings

    # 3. Create a clean Settings instance for test
    test_settings = app_config.Settings(
        demo_mode=False,
        secret_key="test_secret_key_for_signing_sessions_12345",
        gemini_api_key="test_key"
    )
    app_config._settings = test_settings

    yield tmp_settings_file

    # 4. Restore original Settings
    app_config._settings = orig_settings


def test_auth_status_demo_mode(setup_auth_test):
    # Set demo_mode = True
    app_config.get_settings().demo_mode = True

    client = TestClient(app)
    response = client.get("/api/auth/status")
    assert response.status_code == 200
    data = response.json()
    assert data["authenticated"] is True
    assert data["demo_mode"] is True
    assert data["pin_set"] is True


def test_auth_status_production_mode_unauthenticated_no_pin(setup_auth_test):
    # Set demo_mode = False, and no pin is loaded/saved
    app_config.get_settings().demo_mode = False

    client = TestClient(app)
    response = client.get("/api/auth/status")
    assert response.status_code == 200
    data = response.json()
    assert data["authenticated"] is False
    assert data["demo_mode"] is False
    assert data["pin_set"] is False


def test_auth_status_production_mode_authenticated_with_pin(setup_auth_test):
    # Set demo_mode = False, save a mock PIN hash to simulate PIN is set
    app_config.get_settings().demo_mode = False

    # We can use hash_pin to hash a mock pin
    hashed = app_auth.hash_pin("1234")
    api_auth._save_pin_hash(hashed)

    client = TestClient(app)

    # Check unauthenticated status but pin is set
    response = client.get("/api/auth/status")
    assert response.status_code == 200
    data = response.json()
    assert data["authenticated"] is False
    assert data["demo_mode"] is False
    assert data["pin_set"] is True

    # Now create session token and authenticate
    token = app_auth.create_session_token()
    client.cookies.set(app_auth.SESSION_COOKIE, token)

    response = client.get("/api/auth/status")
    assert response.status_code == 200
    data = response.json()
    assert data["authenticated"] is True
    assert data["demo_mode"] is False
    assert data["pin_set"] is True


def test_login_demo_mode(setup_auth_test):
    # Set demo_mode = True
    app_config.get_settings().demo_mode = True

    client = TestClient(app)
    # PIN shouldn't matter in demo mode
    response = client.post("/api/auth/login", json={"pin": "any_pin"})
    assert response.status_code == 200
    assert response.json() == {"success": True}
    assert app_auth.SESSION_COOKIE in response.cookies
    assert response.cookies[app_auth.SESSION_COOKIE] == "demo"


def test_login_production_mode_no_pin_set(setup_auth_test):
    app_config.get_settings().demo_mode = False

    client = TestClient(app)
    # Should raise 400 since PIN is not set yet
    response = client.post("/api/auth/login", json={"pin": "1234"})
    assert response.status_code == 400
    assert "PIN not set" in response.json()["detail"]


def test_login_production_mode_incorrect_and_correct_pin(setup_auth_test):
    app_config.get_settings().demo_mode = False

    # Hash and save pin
    hashed = app_auth.hash_pin("5678")
    api_auth._save_pin_hash(hashed)

    client = TestClient(app)

    # Try incorrect PIN
    response = client.post("/api/auth/login", json={"pin": "wrong"})
    assert response.status_code == 401
    assert "Incorrect PIN" in response.json()["detail"]
    assert app_auth.SESSION_COOKIE not in response.cookies

    # Try correct PIN
    response = client.post("/api/auth/login", json={"pin": "5678"})
    assert response.status_code == 200
    assert response.json() == {"success": True}
    assert app_auth.SESSION_COOKIE in response.cookies
    assert response.cookies[app_auth.SESSION_COOKIE] != "demo"


def test_set_pin(setup_auth_test):
    client = TestClient(app)

    # 1. Short PIN (less than 4 characters)
    response = client.post("/api/auth/set-pin", json={"pin": "12"})
    assert response.status_code == 400
    assert "at least 4 characters" in response.json()["detail"]

    # 2. Valid PIN
    response = client.post("/api/auth/set-pin", json={"pin": "1234"})
    assert response.status_code == 200
    assert response.json() == {"success": True}

    # Verify pin_hash is saved in the mocked settings file
    assert setup_auth_test.exists()
    content = json.loads(setup_auth_test.read_text())
    assert "pin_hash" in content

    # Verify the pin works with verify_pin
    assert app_auth.verify_pin("1234", content["pin_hash"])


def test_logout(setup_auth_test):
    client = TestClient(app)

    # Set a dummy cookie
    client.cookies.set(app_auth.SESSION_COOKIE, "dummy_token")

    response = client.post("/api/auth/logout")
    assert response.status_code == 200
    assert response.json() == {"success": True}

    # The cookie should be deleted or expired
    # In TestClient/requests, deleted cookies typically have value empty or are removed
    assert response.cookies.get(app_auth.SESSION_COOKIE) in (None, "")
