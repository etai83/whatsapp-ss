import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.lib import config as app_config
from app.lib import auth as app_auth

@pytest.fixture
def test_client(tmp_path):
    # Save original settings
    orig_settings = app_config._settings

    # Create test settings with deterministic Secret Key
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345",
    )

    # Override settings
    app_config._settings = test_settings

    # Create test client and add authentication cookie
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    yield client

    # Restore original settings
    app_config._settings = orig_settings


def test_get_media_file_invalid_extension(test_client, tmp_path):
    # Create a temporary file with an invalid extension
    invalid_file = tmp_path / "test.invalid"
    invalid_file.write_text("dummy content")

    # Request the file through the API
    response = test_client.get(f"/api/media/file?path={invalid_file}")

    # Assert 403 Forbidden and "File type not allowed" response
    assert response.status_code == 403
    assert response.json()["detail"] == "File type not allowed"


def test_get_media_file_success(test_client, tmp_path):
    # Create a temporary file with a valid extension (e.g. .png)
    valid_file = tmp_path / "test.png"
    file_content = b"fake image bytes"
    valid_file.write_bytes(file_content)

    # Request the file through the API
    response = test_client.get(f"/api/media/file?path={valid_file}")

    # Assert 200 OK and matching content
    assert response.status_code == 200
    assert response.content == file_content


def test_get_media_file_not_found(test_client, tmp_path):
    # Construct a non-existent file path
    non_existent_file = tmp_path / "does_not_exist.png"

    # Request the file through the API
    response = test_client.get(f"/api/media/file?path={non_existent_file}")

    # Assert 404 Not Found
    assert response.status_code == 404
    assert response.json()["detail"] == "File not found"


def test_get_media_file_invalid_path_directory(test_client, tmp_path):
    # Use a directory path instead of a file
    dir_path = tmp_path / "sub_directory"
    dir_path.mkdir()

    # Request the directory through the API
    response = test_client.get(f"/api/media/file?path={dir_path}")

    # Assert 400 Bad Request
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid path"
