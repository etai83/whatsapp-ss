import pytest
import json
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.lib import config as app_config
from app.lib import auth as app_auth
from app.lib import gemini as app_gemini


@pytest.fixture(autouse=True)
def setup_settings_test(tmp_path, monkeypatch):
    # Backup original settings
    orig_settings = app_config._settings
    orig_settings_file = Path("./settings.json")
    orig_settings_content = None
    if orig_settings_file.exists():
        orig_settings_content = orig_settings_file.read_text()
        orig_settings_file.unlink()

    # Create temporary clean settings
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345",
        GEMINI_API_KEY="original_test_key"
    )
    app_config._settings = test_settings
    app_gemini._client = None
    app_gemini._client_api_key = None

    yield

    # Clean up test settings file
    if orig_settings_file.exists():
        orig_settings_file.unlink()

    # Restore original settings
    if orig_settings_content is not None:
        orig_settings_file.write_text(orig_settings_content)

    app_config._settings = orig_settings
    app_gemini._client = None
    app_gemini._client_api_key = None


def test_get_and_patch_settings():
    # 1. Initialize client and authenticate
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    # 2. Get settings and verify original API key is present
    response = client.get("/api/settings")
    assert response.status_code == 200
    data = response.json()
    assert data["gemini_api_key"] == "original_test_key"

    # 3. Patch settings with a new Gemini API key
    payload = {
        "llm_backend": "gemini",
        "gemini_api_key": "new_updated_key",
        "ollama_base_url": "http://localhost:11434",
        "ollama_model": "gemma3:12b",
        "drive_sync_enabled": False,
        "drive_folder_id": "",
        "sync_hour": 3,
        "sync_minute": 30,
        "sync_limit": 500,
        "include_groups": True,
        "include_individuals": True,
        "dark_mode": True
    }
    response = client.patch("/api/settings", json=payload)
    assert response.status_code == 200
    patched_data = response.json()
    assert patched_data["gemini_api_key"] == "new_updated_key"
    assert patched_data["dark_mode"] is True
    assert patched_data["sync_limit"] == 500

    # 4. Verify settings.json file exists and is populated correctly
    settings_file = Path("./settings.json")
    assert settings_file.exists()
    file_content = json.loads(settings_file.read_text())
    assert file_content["gemini_api_key"] == "new_updated_key"
    assert file_content["sync_limit"] == 500

    # 5. Verify the in-memory config singleton has also been updated
    current_settings = app_config.get_settings()
    assert current_settings.gemini_api_key == "new_updated_key"
    assert current_settings.sync_hour == 3
    assert current_settings.sync_minute == 30
    assert current_settings.sync_limit == 500


def test_dynamic_gemini_client_updates():
    # 1. Access client initially, verify cached key
    client_1 = app_gemini._get_client()
    assert app_gemini._client_api_key == "original_test_key"

    # 2. Update config manually (simulating patch reload)
    settings = app_config.get_settings()
    settings.gemini_api_key = "another_new_key"

    # 3. Access client again, verify client is recreated and cached key is updated
    client_2 = app_gemini._get_client()
    assert app_gemini._client_api_key == "another_new_key"
    assert client_1 is not client_2


def test_insecure_default_secret_key_fixed(monkeypatch):
    # Ensure SECRET_KEY is not in the environment
    monkeypatch.delenv("SECRET_KEY", raising=False)

    # 1. Instantiate Settings and verify secret_key is not the insecure static "changeme"
    settings_1 = app_config.Settings()
    assert settings_1.secret_key != "changeme"
    assert len(settings_1.secret_key) >= 32

    # 2. Instantiate a second Settings object and verify it generates a different key
    settings_2 = app_config.Settings()
    assert settings_2.secret_key != "changeme"
    assert settings_1.secret_key != settings_2.secret_key

    # 3. Verify that if SECRET_KEY is explicitly configured, it uses that configuration
    monkeypatch.setenv("SECRET_KEY", "user_defined_secure_key_123")
    settings_configured = app_config.Settings()
    assert settings_configured.secret_key == "user_defined_secure_key_123"
