import pytest
from unittest.mock import MagicMock, patch
from google.genai import types
from app.lib import config as app_config
from app.lib import gemini as app_gemini


@pytest.fixture(autouse=True)
def setup_gemini_test(monkeypatch):
    # Reset global cached client
    app_gemini._client = None
    app_gemini._client_api_key = None

    # Force mock settings
    test_settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test_secret_key_for_signing_sessions_12345",
        GEMINI_API_KEY="test_gemini_api_key",
        GEMINI_EMBEDDING_MODEL="models/gemini-embedding-2",
        GEMINI_CHAT_MODEL="gemini-2.5-flash",
    )
    monkeypatch.setattr(app_config, "_settings", test_settings)

    yield

    # Reset again
    app_gemini._client = None
    app_gemini._client_api_key = None


@pytest.mark.asyncio
async def test_embed_text():
    # Mocking genai.Client
    mock_client = MagicMock()
    mock_result = MagicMock()

    # Structure: result.embeddings[0].values
    mock_values = [0.1, 0.2, 0.3]
    mock_embedding = MagicMock()
    mock_embedding.values = mock_values
    mock_result.embeddings = [mock_embedding]

    mock_client.models.embed_content.return_value = mock_result

    with patch("google.genai.Client", return_value=mock_client):
        result = await app_gemini.embed_text("Hello World")

        # Assertions
        assert result == mock_values
        mock_client.models.embed_content.assert_called_once_with(
            model="models/gemini-embedding-2",
            contents="Hello World",
            config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
        )


@pytest.mark.asyncio
async def test_embed_image():
    # Mocking genai.Client
    mock_client = MagicMock()
    mock_result = MagicMock()

    # Structure: result.embeddings[0].values
    mock_values = [0.4, 0.5, 0.6]
    mock_embedding = MagicMock()
    mock_embedding.values = mock_values
    mock_result.embeddings = [mock_embedding]

    mock_client.models.embed_content.return_value = mock_result

    with patch("google.genai.Client", return_value=mock_client):
        image_bytes = b"fake_image_data"
        result = await app_gemini.embed_image(image_bytes, mime_type="image/png")

        # Assertions
        assert result == mock_values

        # We need to assert that embed_content was called with a Part object
        # which has correct data and mime_type.
        call_args, call_kwargs = mock_client.models.embed_content.call_args
        assert call_kwargs["model"] == "models/gemini-embedding-2"
        assert isinstance(call_kwargs["config"], types.EmbedContentConfig)
        assert call_kwargs["config"].task_type == "RETRIEVAL_QUERY"

        # Verify contents Part object
        part = call_kwargs["contents"]
        assert isinstance(part, types.Part)
        assert part.inline_data.data == image_bytes
        assert part.inline_data.mime_type == "image/png"


@pytest.mark.asyncio
async def test_transcribe_audio():
    # Mocking genai.Client
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "   This is the transcribed audio.   "

    mock_client.models.generate_content.return_value = mock_response

    with patch("google.genai.Client", return_value=mock_client):
        audio_bytes = b"fake_audio_data"
        result = await app_gemini.transcribe_audio(audio_bytes, mime_type="audio/ogg")

        # Assertions
        assert result == "This is the transcribed audio."

        call_args, call_kwargs = mock_client.models.generate_content.call_args
        assert call_kwargs["model"] == "gemini-2.5-flash"

        contents = call_kwargs["contents"]
        assert len(contents) == 2
        assert contents[0] == "Please transcribe this audio message accurately."

        part = contents[1]
        assert isinstance(part, types.Part)
        assert part.inline_data.data == audio_bytes
        assert part.inline_data.mime_type == "audio/ogg"


@pytest.mark.asyncio
async def test_chat_stream():
    # Mocking genai.Client
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "This is the LLM assistant response."

    mock_client.models.generate_content.return_value = mock_response

    with patch("google.genai.Client", return_value=mock_client):
        chunks = []
        async for chunk in app_gemini.chat_stream("You are an assistant.", "Hello"):
            chunks.append(chunk)

        # Assertions
        assert chunks == ["This is the LLM assistant response."]

        call_args, call_kwargs = mock_client.models.generate_content.call_args
        assert call_kwargs["model"] == "gemini-2.5-flash"
        assert call_kwargs["contents"] == "Hello"

        config = call_kwargs["config"]
        assert isinstance(config, types.GenerateContentConfig)
        assert config.system_instruction == "You are an assistant."


@pytest.mark.asyncio
async def test_chat_stream_empty_response():
    # Mocking genai.Client
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = ""

    mock_client.models.generate_content.return_value = mock_response

    with patch("google.genai.Client", return_value=mock_client):
        chunks = []
        async for chunk in app_gemini.chat_stream("You are an assistant.", "Hello"):
            chunks.append(chunk)

        # Assertions
        assert chunks == []
