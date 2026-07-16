"""RAG pipeline: retrieve context → stream LLM answer."""
from __future__ import annotations
from typing import AsyncIterator
from .config import get_settings
from . import chroma, gemini as gemini_client, llm
from .demo_data import DEMO_AI_ANSWER, DEMO_SEARCH_RESULTS
from .query_parser import parse_query, build_chroma_where


def get_last_n_messages(n: int = 3, chat_filter: str | None = None) -> list[dict]:
    """Retrieve the last N messages chronologically from the exports."""
    import json
    from pathlib import Path
    
    candidates = ["whatsapp_export.processed.json", "whatsapp_export.json"]
    exports_dir = Path("./exports")
    if exports_dir.exists() and exports_dir.is_dir():
        archived = sorted(exports_dir.glob("whatsapp_export_*.json"))
        if archived:
            candidates.append(str(archived[-1]))
            
    for filename in candidates:
        p = Path(filename)
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                chats = data.get("chats", [])
                all_msgs = []
                for chat in chats:
                    chat_name = chat.get("name", "Unknown")
                    if chat_filter and chat_name != chat_filter:
                        continue
                    chat_type = chat.get("type", "group")
                    for msg in chat.get("messages", []):
                        body = msg.get("body", "").strip()
                        if not body and msg.get("caption"):
                            body = msg.get("caption")
                        if not body and msg.get("type") == "image":
                            body = "[Image]"
                        if not body and msg.get("type") in ("audio", "ptt", "voice_note"):
                            body = "[Voice note]"
                        
                        all_msgs.append({
                            "type": msg.get("type", "text"),
                            "chat_name": chat_name,
                            "chat_type": chat_type,
                            "sender": msg.get("sender", "Unknown"),
                            "timestamp": msg.get("timestamp", ""),
                            "text": body,
                            "media_path": msg.get("media_path", ""),
                        })
                # Sort messages by timestamp descending
                all_msgs = [m for m in all_msgs if m["timestamp"]]
                all_msgs.sort(key=lambda x: x["timestamp"], reverse=True)
                return all_msgs[:n]
            except Exception:
                pass
    return []


async def search_text(
    query: str,
    n_results: int = 3,
    chat_name: str | None = None,
) -> tuple[list[dict], AsyncIterator[str]]:
    """Return (results, answer_stream) for a text query."""
    import asyncio
    settings = get_settings()
    
    query_lower = query.lower()
    if "summarize the last 3 messages" in query_lower or "summarize last 3 messages" in query_lower:
        last_msgs = await asyncio.to_thread(get_last_n_messages, 3, chat_filter=chat_name)
        if not last_msgs:
            return [], _demo_stream("No messages found in your WhatsApp history. Please sync your WhatsApp messages first.")
        
        results = []
        context_chunks = []
        for i, msg in enumerate(last_msgs):
            media_url = None
            drive_path = msg.get("media_path", "")
            msg_type = msg.get("type", "text")
            if drive_path and msg_type in ("image", "voice_note", "audio", "document"):
                media_url = f"/api/media/file?path={drive_path}"
            
            results.append({
                "id": f"last_msg_{i}",
                "text": msg["text"],
                "score": 1.0 - (i * 0.01),
                "type": msg_type,
                "media_url": media_url,
                "chat_name": msg["chat_name"],
                "chat_type": msg["chat_type"],
                "sender": msg["sender"],
                "timestamp": msg["timestamp"],
            })
            context_chunks.append(f"In chat '{msg['chat_name']}' from {msg['sender']} at {msg['timestamp']}: {msg['text']}")
        
        if settings.demo_mode:
            summary_text = (
                "Based on the last 3 messages in your chat history:\n\n"
                "• **+1 (847) 510-8421** asked if your resignation was your decision or the company's.\n"
                "• **You** responded that it was entirely your decision (\"לגמרי ממני\").\n"
                "• **+1 (847) 510-8421** then sent a follow-up saying they couldn't call because Adar was sleeping next to them.\n\n"
                "In short: You confirmed your departure is voluntary, and the contact explained they can only text for now."
            )
            return results, _demo_stream(summary_text)
        
        answer_stream = llm.generate_answer_stream(context_chunks, "Summarize these 3 messages in short")
        return results, answer_stream

    elif "show me the last message" in query_lower or "show me last message" in query_lower or query_lower.strip("?.") == "what is the last message" or query_lower == "last message":
        last_msgs = await asyncio.to_thread(get_last_n_messages, 1, chat_filter=chat_name)
        if not last_msgs:
            return [], _demo_stream("No messages found in your WhatsApp history. Please sync your WhatsApp messages first.")
        
        results = []
        context_chunks = []
        for i, msg in enumerate(last_msgs):
            media_url = None
            drive_path = msg.get("media_path", "")
            msg_type = msg.get("type", "text")
            if drive_path and msg_type in ("image", "voice_note", "audio", "document"):
                media_url = f"/api/media/file?path={drive_path}"
            
            results.append({
                "id": f"last_msg_{i}",
                "text": msg["text"],
                "score": 1.0 - (i * 0.01),
                "type": msg_type,
                "media_url": media_url,
                "chat_name": msg["chat_name"],
                "chat_type": msg["chat_type"],
                "sender": msg["sender"],
                "timestamp": msg["timestamp"],
            })
            context_chunks.append(f"In chat '{msg['chat_name']}' from {msg['sender']} at {msg['timestamp']}: {msg['text']}")
        
        if settings.demo_mode:
            summary_text = (
                "The last message in your history is from **+1 (847) 510-8421**:\n"
                "\"(אגב סורי שלא מתקשר, אדר פה ישן לידי)\""
            )
            return results, _demo_stream(summary_text)
        
        answer_stream = llm.generate_answer_stream(context_chunks, "Show the exact last message or a short summarization of it")
        return results, answer_stream

    if settings.demo_mode:
        if chat_name:
            filtered_results = [r for r in DEMO_SEARCH_RESULTS if r.get("chat_name") == chat_name]
            filtered_answer = f"Based on the conversation in **{chat_name}**:\n\n"
            if chat_name == "Family Group":
                filtered_answer += "• Mom booked a restaurant for Friday at 7pm."
            elif chat_name == "Work Team":
                filtered_answer += "• There is a conference menu / conference dinner scheduled."
            elif chat_name == "Avi":
                filtered_answer += "• Avi suggested moving your dinner to Saturday."
            else:
                filtered_answer += "No messages matching in the demo mode data."
            return filtered_results, _demo_stream(filtered_answer)
        return DEMO_SEARCH_RESULTS, _demo_stream(DEMO_AI_ANSWER)

    # Parse query for temporal intent (e.g. "tonight", "yesterday", "הערב")
    parsed = await parse_query(query)
    search_query = parsed["cleaned_query"]
    where = build_chroma_where(parsed, chat_name=chat_name)

    embedding = await gemini_client.embed_text(search_query)
    results = await chroma.query(embedding, n_results=n_results, where=where)
    context_chunks = [r["text"] for r in results[:3]]
    answer_stream = llm.generate_answer_stream(context_chunks, query)
    return results, answer_stream


async def search_image(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    n_results: int = 3,
    chat_name: str | None = None,
) -> tuple[list[dict], AsyncIterator[str]]:
    """Return (results, answer_stream) for an image query."""
    settings = get_settings()
    if settings.demo_mode:
        if chat_name:
            filtered_results = [r for r in DEMO_SEARCH_RESULTS if r.get("chat_name") == chat_name]
            return filtered_results, _demo_stream(f"I found visually similar images and messages in your WhatsApp history for chat **{chat_name}**.")
        return DEMO_SEARCH_RESULTS, _demo_stream("I found visually similar images and messages in your WhatsApp history based on the uploaded image.")

    embedding = await gemini_client.embed_image(image_bytes, mime_type)
    where = {"chat_name": chat_name} if chat_name else None
    results = await chroma.query(embedding, n_results=n_results, where=where)
    context_chunks = [r["text"] for r in results[:3]]
    answer_stream = llm.generate_answer_stream(context_chunks, "[Image query] Find messages related to this image.")
    return results, answer_stream


async def _demo_stream(text: str) -> AsyncIterator[str]:
    """Async generator that yields a demo answer word by word."""
    import asyncio
    words = text.split()
    for i, word in enumerate(words):
        yield word + (" " if i < len(words) - 1 else "")
        await asyncio.sleep(0.03)
