import pytest
import os
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.lib import config as app_config
from app.lib import auth as app_auth

@pytest.fixture(autouse=True)
def setup_test_settings():
    orig_settings = app_config._settings
    test_settings = app_config.Settings(
        DEMO_MODE=True,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345"
    )
    app_config._settings = test_settings
    yield
    app_config._settings = orig_settings

def test_get_media_file_security_and_validation():
    # Ensure media directory exists
    media_dir = Path("media")
    media_created = False
    if not media_dir.exists():
        media_dir.mkdir(parents=True)
        media_created = True

    # Create a dummy media file
    dummy_file = media_dir / "test_image.jpg"
    dummy_file.write_text("dummy content")

    # Create a non-allowed suffix file
    bad_suffix_file = media_dir / "test_script.sh"
    bad_suffix_file.write_text("echo 'hello'")

    # Generate an authenticated session cookie
    session_token = app_auth.create_session_token()

    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    try:
        # Test 1: Valid access to a media file
        response = client.get("/api/media/file", params={"path": str(dummy_file)})
        assert response.status_code == 200
        assert response.text == "dummy content"

        # Test 2: Valid access via relative path with parent dir reference, but still inside media
        response = client.get("/api/media/file", params={"path": "media/../media/test_image.jpg"})
        assert response.status_code == 200
        assert response.text == "dummy content"

        # Test 3: Attempted path traversal (outside media directory)
        response = client.get("/api/media/file", params={"path": "media/../../pyproject.toml"})
        assert response.status_code == 403
        assert "Access denied" in response.json()["detail"]

        # Test 4: Attempted path traversal to an absolute system path
        response = client.get("/api/media/file", params={"path": "/etc/passwd"})
        assert response.status_code == 403
        assert "Access denied" in response.json()["detail"]

        # Test 5: File does not exist inside media directory
        response = client.get("/api/media/file", params={"path": "media/nonexistent_file.png"})
        assert response.status_code == 404
        assert "File not found" in response.json()["detail"]

        # Test 6: File has an invalid suffix / is not allowed
        response = client.get("/api/media/file", params={"path": str(bad_suffix_file)})
        assert response.status_code == 403
        assert "File type not allowed" in response.json()["detail"]

    finally:
        # Cleanup
        if dummy_file.exists():
            dummy_file.unlink()
        if bad_suffix_file.exists():
            bad_suffix_file.unlink()
        if media_created and media_dir.exists():
            try:
                media_dir.rmdir()
            except Exception:
                pass
