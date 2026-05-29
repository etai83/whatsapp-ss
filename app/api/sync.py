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


# ─── Manual Backup and Sync helpers/endpoints ───────────────────────────────────

import zipfile
import shutil
from fastapi.responses import FileResponse
from fastapi import BackgroundTasks
import os

def get_latest_export_file() -> tuple[Path | None, str | None]:
    """Returns (path, filename) of the latest exported JSON file."""
    exports_dir = Path("./exports")
    if exports_dir.exists():
        json_files = list(exports_dir.glob("whatsapp_export_*.json"))
        if json_files:
            latest = max(json_files, key=lambda f: f.stat().st_mtime)
            return latest, latest.name
    
    # Fallback to the root whatsapp_export.json if no archived version exists
    root_export = Path("./whatsapp_export.json")
    if root_export.exists():
        return root_export, root_export.name
        
    return None, None


def get_dir_size(path: Path) -> int:
    """Returns the size of a directory in bytes."""
    if not path.exists():
        return 0
    return sum(f.stat().st_size for f in path.rglob('*') if f.is_file())


def zip_directory(src_dir: Path, dest_zip: Path):
    """Zips a directory recursively."""
    with zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for root, _, files in os.walk(src_dir):
            for file in files:
                file_path = Path(root) / file
                arcname = file_path.relative_to(src_dir)
                zip_file.write(file_path, arcname)


def cleanup_temp_file(path: Path):
    """Deletes a temporary file if it exists."""
    try:
        if path.exists():
            path.unlink()
    except Exception:
        pass


@router.get("/locations")
async def get_locations(_: None = Depends(require_auth)):
    """Get absolute paths and sizes of local files/folders."""
    export_path, export_name = get_latest_export_file()
    settings = get_settings()
    chroma_path = Path(settings.chroma_db_path)
    
    export_data = {
        "exists": False,
        "path": None,
        "filename": None,
        "size_bytes": 0
    }
    if export_path and export_path.exists():
        export_data = {
            "exists": True,
            "path": str(export_path.resolve()),
            "filename": export_name,
            "size_bytes": export_path.stat().st_size
        }
        
    chroma_data = {
        "exists": False,
        "path": str(chroma_path.resolve()),
        "size_bytes": 0
    }
    if chroma_path.exists():
        chroma_data["exists"] = True
        chroma_data["size_bytes"] = get_dir_size(chroma_path)
        
    return {
        "export_json": export_data,
        "chroma_db": chroma_data
    }


@router.get("/download/export")
async def download_export(_: None = Depends(require_auth)):
    """Download the latest export JSON file."""
    path, filename = get_latest_export_file()
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="No export file found.")
    return FileResponse(
        path=path,
        filename=filename,
        media_type="application/json"
    )


@router.get("/download/indexes")
async def download_indexes(background_tasks: BackgroundTasks, _: None = Depends(require_auth)):
    """Zip ChromaDB and return it as a download."""
    settings = get_settings()
    chroma_path = Path(settings.chroma_db_path)
    if not chroma_path.exists():
        raise HTTPException(status_code=404, detail="ChromaDB index does not exist.")
    
    # Create temp zip file
    temp_dir = Path("./scratch")
    temp_dir.mkdir(exist_ok=True)
    temp_zip = temp_dir / "chroma_db_download.zip"
    
    try:
        zip_directory(chroma_path, temp_zip)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to zip ChromaDB: {e}")
        
    background_tasks.add_task(cleanup_temp_file, temp_zip)
    return FileResponse(
        path=temp_zip,
        filename="chroma_db.zip",
        media_type="application/zip"
    )


@router.post("/backup/export")
async def backup_export_to_drive(_: None = Depends(require_auth)):
    """Upload the latest export JSON file to Google Drive."""
    settings = get_settings()
    if settings.demo_mode:
        return {"success": False, "message": "Google Drive upload is not supported in Demo mode."}
    if not settings.google_drive_folder_id:
        return {"success": False, "message": "Google Drive Folder ID is not configured."}
        
    path, filename = get_latest_export_file()
    if not path or not path.exists():
        return {"success": False, "message": "No export file found to upload."}
        
    from app.lib.drive import upload_file
    success = upload_file(
        local_path=path,
        parent_folder_id=settings.google_drive_folder_id,
        mime_type="application/json",
        remote_filename=filename
    )
    if success:
        return {"success": True, "message": f"Successfully uploaded {filename} to Google Drive."}
    else:
        return {"success": False, "message": "Failed to upload file to Google Drive. Check server logs."}


@router.post("/backup/indexes")
async def backup_indexes_to_drive(_: None = Depends(require_auth)):
    """Upload the ChromaDB index to Google Drive."""
    settings = get_settings()
    if settings.demo_mode:
        return {"success": False, "message": "Google Drive upload is not supported in Demo mode."}
    if not settings.google_drive_folder_id:
        return {"success": False, "message": "Google Drive Folder ID is not configured."}
        
    chroma_path = Path(settings.chroma_db_path)
    if not chroma_path.exists():
        return {"success": False, "message": "ChromaDB index does not exist."}
        
    from app.lib.drive import sync_chroma_to_drive
    success = sync_chroma_to_drive()
    if success:
        return {"success": True, "message": "Successfully uploaded chroma_db.zip to Google Drive."}
    else:
        return {"success": False, "message": "Failed to upload ChromaDB index to Google Drive. Check server logs."}

