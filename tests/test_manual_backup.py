import pytest
import json
import zipfile
from pathlib import Path
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from app.main import app
from app.lib import config as app_config
from app.lib import auth as app_auth


@pytest.fixture(autouse=True)
def setup_test_files(tmp_path, monkeypatch):
    # Setup paths
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345",
        GEMINI_API_KEY="test_gemini_key",
        GOOGLE_DRIVE_FOLDER_ID="test_folder_id",
        CHROMA_DB_PATH=str(tmp_path / "chroma_db"),
        HIGH_WATER_MARK_PATH=str(tmp_path / "daemon_state.json")
    )
    
    # Force settings in-memory
    app_config._settings = test_settings
    
    # Create test export file
    exports_dir = Path("./exports")
    exports_dir.mkdir(exist_ok=True)
    test_export = exports_dir / "whatsapp_export_2026-05-28T12-00-00.json"
    test_export.write_text(json.dumps({"test": "data"}))
    
    # Create test chroma DB directory
    chroma_db_dir = Path(test_settings.chroma_db_path)
    chroma_db_dir.mkdir(exist_ok=True)
    (chroma_db_dir / "sqlite.db").write_text("dummy database content")

    yield test_settings, test_export, chroma_db_dir

    # Clean up files
    if test_export.exists():
        test_export.unlink()
    if exports_dir.exists() and not list(exports_dir.iterdir()):
        exports_dir.rmdir()
        
    import shutil
    if chroma_db_dir.exists():
        shutil.rmtree(chroma_db_dir)
    
    # Clean up scratch zip if it remains
    temp_zip = Path("./scratch/chroma_db_download.zip")
    if temp_zip.exists():
        temp_zip.unlink()
    if Path("./scratch").exists() and not list(Path("./scratch").iterdir()):
        Path("./scratch").rmdir()


def test_locations_endpoint(setup_test_files):
    test_settings, test_export, chroma_db_dir = setup_test_files
    
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)
    
    response = client.get("/api/sync/locations")
    assert response.status_code == 200
    
    data = response.json()
    assert data["export_json"]["exists"] is True
    assert data["export_json"]["filename"] == test_export.name
    assert "whatsapp_export_2026-05-28T12-00-00.json" in data["export_json"]["path"]
    
    assert data["chroma_db"]["exists"] is True
    assert data["chroma_db"]["size_bytes"] > 0


def test_download_export(setup_test_files):
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)
    
    response = client.get("/api/sync/download/export")
    assert response.status_code == 200
    assert response.json() == {"test": "data"}


def test_download_indexes(setup_test_files):
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)
    
    response = client.get("/api/sync/download/indexes")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    
    # Validate the zip file structure
    import io
    zip_bytes = io.BytesIO(response.content)
    with zipfile.ZipFile(zip_bytes) as zf:
        namelist = zf.namelist()
        assert "sqlite.db" in namelist


@patch("app.lib.drive.upload_file")
def test_backup_export(mock_upload_file, setup_test_files):
    mock_upload_file.return_value = "new_file_id"
    
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)
    
    response = client.post("/api/sync/backup/export")
    assert response.status_code == 200
    assert response.json()["success"] is True
    assert "Successfully uploaded" in response.json()["message"]
    mock_upload_file.assert_called_once()


@patch("app.lib.drive.sync_chroma_to_drive")
def test_backup_indexes(mock_sync_chroma_to_drive, setup_test_files):
    mock_sync_chroma_to_drive.return_value = True
    
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)
    
    response = client.post("/api/sync/backup/indexes")
    assert response.status_code == 200
    assert response.json()["success"] is True
    assert "Successfully uploaded" in response.json()["message"]
    mock_sync_chroma_to_drive.assert_called_once()
