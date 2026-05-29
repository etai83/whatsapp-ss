import pytest
import json
import asyncio
from pathlib import Path
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient

from app.main import app
from app.lib import config as app_config
from app.lib import chroma as app_chroma
from app.lib import auth as app_auth
from daemon.main import run_sync_cycle
from daemon.state import SyncState

@pytest.fixture(autouse=True)
def setup_test_env(tmp_path):
    # Setup temporary paths
    test_chroma_path = tmp_path / "chroma_db"
    test_state_path = tmp_path / "daemon_state.json"
    
    # Save original settings
    orig_settings = app_config._settings
    
    # Create test settings
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        CHROMA_DB_PATH=str(test_chroma_path),
        HIGH_WATER_MARK_PATH=str(test_state_path),
        SECRET_KEY="test_secret_key_for_signing_sessions_12345",
        LLM_BACKEND="gemini"
    )
    
    # Override settings and reset chroma cache
    app_config._settings = test_settings
    app_chroma._client = None
    app_chroma._collection = None
    
    yield {
        "chroma_path": test_chroma_path,
        "state_path": test_state_path,
        "settings": test_settings
    }
    
    # Clean up files created during testing
    for filename in ["whatsapp_export.json", "whatsapp_export.processed.json", "sync_trigger"]:
        p = Path(filename)
        if p.exists():
            p.unlink()
            
    # Restore settings
    app_config._settings = orig_settings
    app_chroma._client = None
    app_chroma._collection = None

@pytest.mark.asyncio
async def test_sync_and_search_flow():
    # 1. Create a dummy export file with a distinct last message
    test_export_file = Path("./whatsapp_export.json")
    mock_export_data = {
        "exported_at": "2026-05-27T18:51:12.000Z",
        "chats": [
            {
                "name": "+1 (847) 510-8421",
                "type": "individual",
                "messages": [
                    {
                        "type": "text",
                        "sender": "You",
                        "body": "Hello",
                        "timestamp": "2026-05-27T18:30:00.000Z"
                    },
                    {
                        "type": "text",
                        "sender": "+1 (847) 510-8421",
                        "body": "The secret code is 998877",
                        "timestamp": "2026-05-27T18:45:00.000Z"
                    }
                ]
            }
        ]
    }
    test_export_file.write_text(json.dumps(mock_export_data), encoding="utf-8")

    # 2. Mock Gemini API calls and Subprocess client execution
    mock_embedding = [0.1] * 768
    
    # Mock the process returned by asyncio.create_subprocess_exec
    mock_proc = AsyncMock()
    mock_proc.communicate.return_value = (b"capture completed successfully", b"")
    mock_proc.returncode = 0

    with patch("app.lib.gemini.embed_text", new_callable=AsyncMock, return_value=mock_embedding) as mock_embed, \
         patch("app.lib.gemini.chat_stream") as mock_chat_stream, \
         patch("daemon.main.asyncio.create_subprocess_exec", new_callable=AsyncMock, return_value=mock_proc) as mock_exec:
         
        # Set up mock generator for chat_stream
        async def mock_stream(system_prompt, user_prompt):
            assert "The secret code is 998877" in user_prompt
            yield "The exact last message was: The secret code is 998877"
            
        mock_chat_stream.side_effect = mock_stream

        # 3. Run the synchronization cycle
        state = SyncState(app_config.get_settings().high_water_mark_path)
        await run_sync_cycle(state)

        # Verify subprocess was called for node capture script
        mock_exec.assert_called_once()
        
        # Verify sync worked
        assert not test_export_file.exists(), "Original export file should be renamed/archived"
        exports_dir = Path("./exports")
        archived_files = list(exports_dir.glob("whatsapp_export_*.json"))
        assert len(archived_files) > 0, "Processed export file should be archived in exports dir"
        
        # Verify sync state was finished successfully
        state_dict = state.to_dict()
        assert state_dict["status"] == "success"
        assert state_dict["messages_processed"] > 0
        assert state_dict["errors"] == 0

        # 4. Search for the last message using the client
        # Generate an authenticated session cookie
        session_token = app_auth.create_session_token()
        
        client = TestClient(app)
        client.cookies.set("al_session", session_token)
        
        # Call the search endpoint
        response = client.post("/api/search/text", json={"query": "show me the last message"})
        
        assert response.status_code == 200
        
        # Parse the SSE stream response
        lines = response.text.split("\n")
        done_seen = False
        answer_chunks = []
        results = []
        
        for line in lines:
            if line.startswith("data: "):
                data_json = json.loads(line[6:])
                if data_json.get("type") == "results":
                    results = data_json.get("results")
                elif data_json.get("type") == "answer_chunk":
                    answer_chunks.append(data_json.get("chunk"))
                elif data_json.get("type") == "done":
                    done_seen = True
                    
        assert done_seen, "Done event was not received"
        assert len(results) > 0, "No search results returned"
        assert results[0]["text"] == "The secret code is 998877", "Last message text not returned in results"
        
        full_answer = "".join(answer_chunks)
        assert "The secret code is 998877" in full_answer, f"Answer did not contain expected content. Got: {full_answer}"
        
        # Verify the Gemini embed/chat endpoints were called
        mock_embed.assert_called()
        mock_chat_stream.assert_called()

def test_demo_mode_search_last_message():
    # Configure demo mode settings
    test_settings = app_config.Settings(
        DEMO_MODE=True,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345"
    )
    
    with patch("app.lib.rag.get_last_n_messages") as mock_get_last:
        mock_get_last.return_value = [{
            "type": "text",
            "chat_name": "+1 (847) 510-8421",
            "chat_type": "individual",
            "sender": "+1 (847) 510-8421",
            "timestamp": "2026-05-27T18:40:29.000Z",
            "text": "(אגב סורי שלא מתקשר, אדר פה ישן לידי)"
        }]
        
        with patch("app.lib.config.get_settings", return_value=test_settings), \
             patch("app.lib.auth.get_settings", return_value=test_settings), \
             patch("app.lib.rag.get_settings", return_value=test_settings):
             
            # Generate an authenticated session cookie using test credentials
            session_token = app_auth.create_session_token()
            
            client = TestClient(app)
            client.cookies.set("al_session", session_token)
            
            response = client.post("/api/search/text", json={"query": "show me the last message"})
            assert response.status_code == 200
            
            # Parse responses
            lines = response.text.split("\n")
            done_seen = False
            answer_chunks = []
            results = []
            
            for line in lines:
                if line.startswith("data: "):
                    data_json = json.loads(line[6:])
                    if data_json.get("type") == "results":
                        results = data_json.get("results")
                    elif data_json.get("type") == "answer_chunk":
                        answer_chunks.append(data_json.get("chunk"))
                    elif data_json.get("type") == "done":
                        done_seen = True
            
            assert done_seen
            assert len(results) == 1
            assert results[0]["text"] == "(אגב סורי שלא מתקשר, אדר פה ישן לידי)"
            full_answer = "".join(answer_chunks)
            assert "The last message in your history is from" in full_answer


def test_sync_trigger_endpoint_with_limit():
    session_token = app_auth.create_session_token()
    client = TestClient(app)
    client.cookies.set("al_session", session_token)

    payload = {"limit": 500}
    with patch("app.api.sync.run_sync_in_background", new_callable=AsyncMock) as mock_run_background:
        response = client.post("/api/sync/trigger", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["message"] == "Sync started in background."
        
        # Verify the background task was scheduled with the correct limit and ignore_hwm=True
        mock_run_background.assert_called_once_with(limit=500, ignore_hwm=True)


def test_search_with_chat_filter():
    # Configure settings
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345"
    )
    
    with patch("app.lib.config.get_settings", return_value=test_settings), \
         patch("app.lib.auth.get_settings", return_value=test_settings), \
         patch("app.lib.rag.get_settings", return_value=test_settings), \
         patch("app.lib.gemini.embed_text", new_callable=AsyncMock, return_value=[0.1]*768) as mock_embed, \
         patch("app.lib.chroma.query", new_callable=AsyncMock, return_value=[]) as mock_chroma_query, \
         patch("app.lib.llm.generate_answer_stream") as mock_generate_stream:
         
        async def mock_stream(*args, **kwargs):
            yield "answer"
        mock_generate_stream.return_value = mock_stream()

        session_token = app_auth.create_session_token()
        client = TestClient(app)
        client.cookies.set("al_session", session_token)
        
        response = client.post("/api/search/text", json={"query": "hello", "chat_name": "Family Group"})
        assert response.status_code == 200
        
        # Consume the streaming response
        for _ in response.iter_lines():
            pass
            
        # Verify chroma.query was called with the correct filter in where clause
        mock_chroma_query.assert_called_once()
        args, kwargs = mock_chroma_query.call_args
        assert kwargs.get("where") == {"chat_name": "Family Group"}

