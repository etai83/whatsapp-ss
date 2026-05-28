"""Google Gemini API client for embeddings, transcription, and chat."""
from __future__ import annotations
import base64
import asyncio
from typing import AsyncIterator
from google import genai
from google.genai import types
from .config import get_settings

_client: genai.Client | None = None
_client_api_key: str | None = None


def _get_client() -> genai.Client:
    global _client, _client_api_key
    settings = get_settings()
    if _client is None or _client_api_key != settings.gemini_api_key:
        _client = genai.Client(api_key=settings.gemini_api_key)
        _client_api_key = settings.gemini_api_key
    return _client


async def embed_text(text: str) -> list[float]:
    client = _get_client()
    settings = get_settings()
    result = await asyncio.to_thread(
        client.models.embed_content,
        model=settings.gemini_embedding_model,
        contents=text,
        config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
    )
    return result.embeddings[0].values


async def embed_image(image_bytes: bytes, mime_type: str = "image/jpeg") -> list[float]:
    client = _get_client()
    settings = get_settings()
    image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
    result = await asyncio.to_thread(
        client.models.embed_content,
        model=settings.gemini_embedding_model,
        contents=image_part,
        config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
    )
    return result.embeddings[0].values


async def transcribe_audio(audio_bytes: bytes, mime_type: str = "audio/ogg") -> str:
    client = _get_client()
    settings = get_settings()
    audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type)
    response = await asyncio.to_thread(
        client.models.generate_content,
        model=settings.gemini_chat_model,
        contents=["Please transcribe this audio message accurately.", audio_part],
    )
    return response.text.strip()


async def chat_stream(system_prompt: str, user_prompt: str) -> AsyncIterator[str]:
    client = _get_client()
    settings = get_settings()
    config = types.GenerateContentConfig(system_instruction=system_prompt)
    response = await asyncio.to_thread(
        client.models.generate_content,
        model=settings.gemini_chat_model,
        contents=user_prompt,
        config=config,
    )
    # Yield the full response as one chunk (non-streaming for simplicity with thread)
    if response.text:
        yield response.text
