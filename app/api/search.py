"""Search endpoint with RAG answer streaming."""
import asyncio
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from fastapi import Request
from ..lib.auth import require_auth
from ..lib import rag
from ..lib.config import get_settings
import json
from datetime import datetime
from pathlib import Path

router = APIRouter(prefix="/api/search", tags=["search"])
HISTORY_FILE = Path("./search_history.json")


def _save_to_history(query: str, query_type: str, result_count: int, image_count: int):
    history = []
    if HISTORY_FILE.exists():
        history = json.loads(HISTORY_FILE.read_text())
    entry = {
        "id": f"h{len(history)+1}",
        "query": query,
        "type": query_type,
        "timestamp": datetime.now().isoformat(),
        "result_count": result_count,
        "image_count": image_count,
    }
    history.insert(0, entry)
    history = history[:100]  # Keep last 100
    HISTORY_FILE.write_text(json.dumps(history, indent=2))


@router.post("/text")
async def search_text(request: Request, _: None = Depends(require_auth)):
    body = await request.json()
    query = body.get("query", "").strip()
    chat_name = body.get("chat_name")
    if chat_name:
        chat_name = chat_name.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    results, answer_stream = await rag.search_text(query, chat_name=chat_name)
    image_count = sum(1 for r in results if r.get("type") == "image")

    settings = get_settings()
    if not settings.demo_mode:
        await asyncio.to_thread(_save_to_history, query, "text", len(results), image_count)

    async def stream():
        # First event: results metadata
        yield f"data: {json.dumps({'type': 'results', 'results': results})}\n\n"
        # Then: answer chunks
        async for chunk in answer_stream:
            yield f"data: {json.dumps({'type': 'answer_chunk', 'chunk': chunk})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.post("/image")
async def search_image(
    file: UploadFile = File(...),
    chat_name: str | None = Form(None),
    _: None = Depends(require_auth),
):
    content = await file.read()
    mime_type = file.content_type or "image/jpeg"
    if chat_name:
        chat_name = chat_name.strip()
    results, answer_stream = await rag.search_image(content, mime_type, chat_name=chat_name)
    image_count = sum(1 for r in results if r.get("type") == "image")

    settings = get_settings()
    if not settings.demo_mode:
        await asyncio.to_thread(_save_to_history, file.filename or "image_query", "image", len(results), image_count)

    async def stream():
        yield f"data: {json.dumps({'type': 'results', 'results': results})}\n\n"
        async for chunk in answer_stream:
            yield f"data: {json.dumps({'type': 'answer_chunk', 'chunk': chunk})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
