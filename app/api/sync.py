"""Sync status and trigger endpoints."""
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from ..lib.auth import require_auth
from ..lib.config import get_settings
from ..lib.demo_data import DEMO_SYNC_STATUS
import json
from pydantic import BaseModel
from typing import Optional
from pathlib import Path
from datetime import datetime
import asyncio
from daemon.state import SyncState

router = APIRouter(prefix="/api/sync", tags=["sync"])
STATE_FILE = Path("./daemon_state.json")

_sync_running = False


async def run_sync_in_background(limit: Optional[int] = None, ignore_hwm: bool = False) -> None:
    """Executes a full sync cycle in the background."""
    global _sync_running
    if _sync_running:
        return
    _sync_running = True
    try:
        settings = get_settings()
        state = SyncState(settings.high_water_mark_path)
        
        # Determine the sync limit (passed explicitly, or from settings)
        sync_limit = limit if limit is not None else settings.sync_limit

        if settings.demo_mode:
            # Simulate a 5-second sync cycle for demonstration purposes
            state.start_sync()
            await asyncio.sleep(5)
            import random
            processed = min(sync_limit, random.randint(50, 300))
            state.finish_sync(
                messages_processed=processed,
                media_downloaded=random.randint(5, 25),
                errors=0,
                duration_seconds=5.0,
                chroma_size_mb=48.3,
            )
        else:
            # Run the real sync pipeline
            from daemon.main import run_sync_cycle
            await run_sync_cycle(state, limit=sync_limit, ignore_hwm=ignore_hwm)

    except Exception as e:
        from loguru import logger
        logger.error(f"Error in background sync: {e}")
        try:
            state = SyncState(get_settings().high_water_mark_path)
            state.increment_errors()
        except Exception:
            pass
    finally:
        _sync_running = False


@router.get("/status")
async def sync_status(_: None = Depends(require_auth)):
    settings = get_settings()
    status_data = {
        "last_sync": None,
        "status": "never_run",
        "messages_processed": 0,
        "media_downloaded": 0,
        "errors": 0,
        "duration_seconds": 0,
        "next_sync": None,
        "chroma_size_mb": 0,
        "qr_code": None,
    }
    
    if STATE_FILE.exists():
        try:
            status_data.update(json.loads(STATE_FILE.read_text()))
        except Exception:
            pass
    elif settings.demo_mode:
        return DEMO_SYNC_STATUS

    # Check for QR code file
    qr_file = Path("./qr_code.txt")
    if qr_file.exists():
        try:
            status_data["qr_code"] = qr_file.read_text().strip()
        except Exception:
            pass

    return status_data


class SyncTriggerRequest(BaseModel):
    limit: Optional[int] = None


@router.post("/trigger")
async def trigger_sync(
    background_tasks: BackgroundTasks,
    payload: Optional[SyncTriggerRequest] = None,
    _: None = Depends(require_auth),
):
    global _sync_running
    if _sync_running:
        return {"success": False, "message": "Sync is already running."}

    state = SyncState(get_settings().high_water_mark_path)
    if state._state.get("status") == "running":
        return {"success": False, "message": "Sync is already running."}

    limit = payload.limit if payload else None
    ignore_hwm = limit is not None
    background_tasks.add_task(run_sync_in_background, limit=limit, ignore_hwm=ignore_hwm)
    return {"success": True, "message": "Sync started in background."}


@router.post("/reset")
async def reset_index(_: None = Depends(require_auth)):
    """Reset the high-water mark and wipe ChromaDB so next sync re-indexes everything."""
    settings = get_settings()
    if settings.demo_mode:
        return {"success": False, "message": "Reset not available in demo mode."}

    try:
        # Clear the high-water mark so all messages are re-processed
        state = SyncState(settings.high_water_mark_path)
        state._state["high_water_mark"] = None
        state._state["status"] = "never_run"
        state._state["messages_processed"] = 0
        state._state["media_downloaded"] = 0
        state._state["errors"] = 0
        state.save()

        # Wipe ChromaDB so embeddings are rebuilt from scratch
        import shutil
        chroma_path = Path(settings.chroma_db_path)
        if chroma_path.exists():
            shutil.rmtree(chroma_path)
            chroma_path.mkdir(parents=True, exist_ok=True)

        # Also reset the in-memory chroma client so it reinitialises
        from ..lib import chroma as app_chroma
        app_chroma._client = None
        app_chroma._collection = None

        return {"success": True, "message": "Index reset. Run Sync now to re-index all messages."}
    except Exception as e:
        from loguru import logger
        logger.error(f"Reset failed: {e}")
        return {"success": False, "message": f"Reset failed: {e}"}


@router.post("/logout-whatsapp")
async def logout_whatsapp(_: None = Depends(require_auth)):
    """Delete WhatsApp Web session directories to force a new QR code login."""
    settings = get_settings()
    if settings.demo_mode:
        return {"success": False, "message": "Not available in demo mode."}

    global _sync_running
    if _sync_running:
        return {"success": False, "message": "Cannot log out while sync is running."}

    import shutil
    try:
        auth_dir = Path("./.wwebjs_auth")
        cache_dir = Path("./.wwebjs_cache")
        qr_file = Path("./qr_code.txt")

        # Kill any Chrome/Node processes that might be holding locks first
        from platform import system
        import subprocess
        
        sys_name = system()
        if sys_name in ("Darwin", "Linux"):
            try:
                # Terminate any browser helper processes
                session_path = auth_dir / "session"
                subprocess.run(["pkill", "-9", "-f", str(session_path)], capture_output=True)
                subprocess.run(["pkill", "-9", "-f", "capture.js"], capture_output=True)
            except Exception:
                pass
        
        # Clean up files & folders
        if auth_dir.exists():
            shutil.rmtree(auth_dir)
        if cache_dir.exists():
            shutil.rmtree(cache_dir)
        if qr_file.exists():
            qr_file.unlink()

        # Reset the status in state file
        state = SyncState(settings.high_water_mark_path)
        state._state["status"] = "never_run"
        state._state["last_error"] = None
        state.save()

        return {"success": True, "message": "WhatsApp session cleared. Scan the new QR code to log in."}
    except Exception as e:
        from loguru import logger
        logger.error(f"Failed to clear WhatsApp session: {e}")
        return {"success": False, "message": f"Failed to clear session: {e}"}
