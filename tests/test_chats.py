import pytest
import json
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.lib import config as app_config
from app.lib import auth as app_auth


@pytest.fixture
def clean_exports():
    # Back up existing exports if any
    exports_dir = Path("./exports")
    archived_backups = []
    
    if exports_dir.exists() and exports_dir.is_dir():
        for file in exports_dir.glob("whatsapp_export_*.json"):
            backup = file.with_suffix(".json.bak")
            file.rename(backup)
            archived_backups.append((file, backup))
            
    # Back up direct export files
    direct_backups = []
    for name in ["whatsapp_export.json", "whatsapp_export.processed.json"]:
        p = Path(name)
        if p.exists():
            backup = p.with_suffix(".json.bak")
            p.rename(backup)
            direct_backups.append((p, backup))
            
    yield
    
    # Restore archived files
    for file, backup in archived_backups:
        if backup.exists():
            backup.rename(file)
            
    # Restore direct files
    for p, backup in direct_backups:
        if backup.exists():
            backup.rename(p)


def test_get_chats_demo_mode():
    # 1. Force DEMO_MODE = True
    orig_settings = app_config._settings
    test_settings = app_config.Settings(
        DEMO_MODE=True,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345",
        GEMINI_API_KEY="test_key"
    )
    app_config._settings = test_settings

    try:
        session_token = app_auth.create_session_token()
        client = TestClient(app)
        client.cookies.set("al_session", session_token)

        response = client.get("/api/chats")
        assert response.status_code == 200
        data = response.json()
        assert "chats" in data
        assert len(data["chats"]) > 0
        assert data["chats"][0]["name"] == "LangTalks Community 2"
        assert data["chats"][0]["message_count"] == 12
    finally:
        app_config._settings = orig_settings


def test_get_chats_production_mode(clean_exports):
    # 1. Force DEMO_MODE = False
    orig_settings = app_config._settings
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345",
        GEMINI_API_KEY="test_key"
    )
    app_config._settings = test_settings

    try:
        # Create a mock export file
        mock_export = {
            "exported_at": "2026-05-28T07:43:22.000Z",
            "chats": [
                {
                    "name": "Test Individual Chat",
                    "type": "individual",
                    "messages": [
                        {
                            "type": "text",
                            "sender": "You",
                            "body": "Hello world",
                            "timestamp": "2026-05-28T06:00:00.000Z"
                        },
                        {
                            "type": "image",
                            "sender": "Test User",
                            "body": "",
                            "timestamp": "2026-05-28T06:05:00.000Z",
                            "media_path": "media/missing_image.jpg"  # Non-existent file => error!
                        }
                    ]
                },
                {
                    "name": "Test Group Chat",
                    "type": "group",
                    "messages": [
                        {
                            "type": "revoked",  # Revoked message => error!
                            "sender": "Group Member",
                            "body": "",
                            "timestamp": "2026-05-28T05:00:00.000Z"
                        }
                    ]
                }
            ]
        }
        
        # Write to whatsapp_export.json
        Path("whatsapp_export.json").write_text(json.dumps(mock_export), encoding="utf-8")

        session_token = app_auth.create_session_token()
        client = TestClient(app)
        client.cookies.set("al_session", session_token)

        response = client.get("/api/chats")
        assert response.status_code == 200
        data = response.json()
        
        # Clean up mock file early
        Path("whatsapp_export.json").unlink()

        assert "chats" in data
        assert len(data["chats"]) == 2
        
        # Verify chats are sorted by latest message (Individual chat has message at 06:05:00, Group chat has message at 05:00:00)
        assert data["chats"][0]["name"] == "Test Individual Chat"
        assert data["chats"][0]["message_count"] == 2
        assert data["chats"][0]["media_count"] == 1
        assert data["chats"][0]["error_count"] == 1  # missing_image.jpg doesn't exist
        
        assert data["chats"][1]["name"] == "Test Group Chat"
        assert data["chats"][1]["message_count"] == 1
        assert data["chats"][1]["media_count"] == 0
        assert data["chats"][1]["error_count"] == 1  # revoked message
    finally:
        app_config._settings = orig_settings
