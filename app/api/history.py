"""Search history endpoints."""
from fastapi import APIRouter, Depends, Query
from fastapi import Request
from ..lib.auth import require_auth
from ..lib.config import get_settings
from ..lib.demo_data import DEMO_HISTORY
import json
from pathlib import Path

router = APIRouter(prefix="/api/history", tags=["history"])
HISTORY_FILE = Path("./search_history.json")


@router.get("")
async def get_history(
    limit: int = Query(default=50, le=200),
    _: None = Depends(require_auth),
):
    settings = get_settings()
    if settings.demo_mode:
        return {"history": DEMO_HISTORY}
    history = []
    if HISTORY_FILE.exists():
        history = json.loads(HISTORY_FILE.read_text())
    return {"history": history[:limit]}


@router.delete("")
async def clear_history(_: None = Depends(require_auth)):
    settings = get_settings()
    if settings.demo_mode:
        return {"success": True}
    if HISTORY_FILE.exists():
        HISTORY_FILE.unlink()
    return {"success": True}


@router.delete("/{item_id}")
async def delete_history_item(item_id: str, _: None = Depends(require_auth)):
    settings = get_settings()
    if settings.demo_mode:
        return {"success": True}
    if HISTORY_FILE.exists():
        history = json.loads(HISTORY_FILE.read_text())
        history = [h for h in history if h["id"] != item_id]
        HISTORY_FILE.write_text(json.dumps(history, indent=2))
    return {"success": True}
