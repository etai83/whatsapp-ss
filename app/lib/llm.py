"""Unified LLM interface — Gemini API or Ollama."""
from __future__ import annotations
from typing import AsyncIterator
import httpx
from .config import get_settings
from . import gemini as gemini_client


async def generate_answer_stream(
    context_chunks: list[str], query: str
) -> AsyncIterator[str]:
    """Stream a RAG answer using the configured LLM backend."""
    settings = get_settings()
    context_text = "\n\n---\n\n".join(context_chunks)
    system_prompt = (
        "You are Archive Lens, an AI assistant that answers questions based on "
        "a user's personal WhatsApp message history. "
        "Answer in the same language as the question (Hebrew or English). "
        "Be concise, friendly, and cite specific details from the messages. "
        "If the context doesn't contain enough information, say so honestly. "
        "Always format your response with a brief introductory sentence, "
        "followed by bullet points for the main summary or specific details."
    )
    user_prompt = (
        f"Based on these WhatsApp messages from my history:\n\n"
        f"{context_text}\n\n"
        f"Please answer this question: {query}"
    )

    if settings.llm_backend == "gemini":
        async for chunk in gemini_client.chat_stream(system_prompt, user_prompt):
            yield chunk
    else:
        async for chunk in _ollama_stream(system_prompt, user_prompt):
            yield chunk


async def _ollama_stream(
    system_prompt: str, user_prompt: str
) -> AsyncIterator[str]:
    settings = get_settings()
    import json
    payload = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "stream": True,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        async with client.stream(
            "POST",
            f"{settings.ollama_base_url}/api/chat",
            json=payload,
        ) as response:
            async for line in response.aiter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        content = data.get("message", {}).get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        pass
