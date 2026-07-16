"""Search history endpoints."""
import asyncio
import json
from pathlib import Path
from fastapi import APIRouter, Depends, Query
from ..lib.auth import require_auth
from ..lib.config import get_settings
from ..lib.demo_data import DEMO_HISTORY

router = APIRouter(prefix="/api/history", tags=["history"])
HISTORY_FILE = Path("./search_history.json")


def _read_history() -> list:
    """Synchronous helper to read history from file."""
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, FileNotFoundError):
            return []
    return []


def _write_history(history: list) -> None:
    """Synchronous helper to write history to file."""
    HISTORY_FILE.write_text(json.dumps(history, indent=2), encoding="utf-8")


def _delete_history_file() -> None:
    """Synchronous helper to delete history file."""
    if HISTORY_FILE.exists():
        try:
            HISTORY_FILE.unlink()
        except FileNotFoundError:
            pass


@router.get("")
async def get_history(
    limit: int = Query(default=50, le=200),
    _: None = Depends(require_auth),
):
    settings = get_settings()
    if settings.demo_mode:
        return {"history": DEMO_HISTORY}

    # Offload blocking I/O and JSON parsing to a thread
    history = await asyncio.to_thread(_read_history)
    return {"history": history[:limit]}


@router.delete("")
async def clear_history(_: None = Depends(require_auth)):
    settings = get_settings()
    if settings.demo_mode:
        return {"success": True}

    # Offload blocking I/O to a thread
    await asyncio.to_thread(_delete_history_file)
    return {"success": True}


@router.delete("/{item_id}")
async def delete_history_item(item_id: str, _: None = Depends(require_auth)):
    settings = get_settings()
    if settings.demo_mode:
        return {"success": True}

    # Perform read-modify-write in a single thread task to avoid race conditions
    def _delete_item():
        history = _read_history()
        updated_history = [h for h in history if h.get("id") != item_id]
        if len(updated_history) != len(history):
            _write_history(updated_history)

    await asyncio.to_thread(_delete_item)
    return {"success": True}
