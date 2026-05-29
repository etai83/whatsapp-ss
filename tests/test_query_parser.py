import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from app.lib.query_parser import parse_query, build_chroma_where, _local_now

def test_build_chroma_where_no_filters():
    parsed = {
        "has_temporal": False,
        "cleaned_query": "hello",
        "start_ts": None,
        "end_ts": None
    }
    assert build_chroma_where(parsed) is None

def test_build_chroma_where_only_chat_name():
    parsed = {
        "has_temporal": False,
        "cleaned_query": "hello",
        "start_ts": None,
        "end_ts": None
    }
    assert build_chroma_where(parsed, chat_name="Family Group") == {"chat_name": "Family Group"}

def test_build_chroma_where_only_temporal():
    parsed = {
        "has_temporal": True,
        "cleaned_query": "dinner",
        "start_ts": "2026-05-29T18:00:00",
        "end_ts": "2026-05-29T23:59:59"
    }
    expected = {
        "$and": [
            {"timestamp": {"$gte": "2026-05-29T18:00:00"}},
            {"timestamp": {"$lte": "2026-05-29T23:59:59"}}
        ]
    }
    assert build_chroma_where(parsed) == expected

def test_build_chroma_where_both_chat_name_and_temporal():
    parsed = {
        "has_temporal": True,
        "cleaned_query": "dinner",
        "start_ts": "2026-05-29T18:00:00",
        "end_ts": "2026-05-29T23:59:59"
    }
    expected = {
        "$and": [
            {"chat_name": "Family Group"},
            {"timestamp": {"$gte": "2026-05-29T18:00:00"}},
            {"timestamp": {"$lte": "2026-05-29T23:59:59"}}
        ]
    }
    assert build_chroma_where(parsed, chat_name="Family Group") == expected

@pytest.mark.asyncio
async def test_parse_query_no_temporal():
    # Mocking google.genai.Client
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = '{"has_temporal": false, "cleaned_query": "hello", "start_ts": null, "end_ts": null}'
    mock_client.models.generate_content.return_value = mock_response

    with patch("google.genai.Client", return_value=mock_client):
        result = await parse_query("hello")
        assert result == {
            "has_temporal": False,
            "cleaned_query": "hello",
            "start_ts": None,
            "end_ts": None
        }

@pytest.mark.asyncio
async def test_parse_query_with_temporal():
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = """
    ```json
    {
      "has_temporal": true,
      "cleaned_query": "what did we say at dinner",
      "start_ts": "2026-05-29T18:00:00",
      "end_ts": "2026-05-29T23:59:59"
    }
    ```
    """
    mock_client.models.generate_content.return_value = mock_response

    with patch("google.genai.Client", return_value=mock_client):
        result = await parse_query("what did we say at dinner tonight")
        assert result == {
            "has_temporal": True,
            "cleaned_query": "what did we say at dinner",
            "start_ts": "2026-05-29T18:00:00",
            "end_ts": "2026-05-29T23:59:59"
        }

@pytest.mark.asyncio
async def test_parse_query_exception_fallback():
    # Force an exception to test fallback behavior
    with patch("google.genai.Client", side_effect=Exception("API limit exceeded")):
        result = await parse_query("hello tonight")
        assert result == {
            "has_temporal": False,
            "cleaned_query": "hello tonight",
            "start_ts": None,
            "end_ts": None
        }
