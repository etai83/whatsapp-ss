"""Archive Lens Sync Daemon — Entry Point.

Runs on a configurable daily schedule:
1. Connects to WhatsApp Web via whatsapp-web.js (Node.js subprocess) or Selenium
2. Captures new messages since the last high-water mark
3. Chunks, transcribes, and embeds content via Gemini
4. Updates ChromaDB and pushes to Google Drive

Usage:
  uv run python daemon/main.py
"""
import asyncio
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta
from loguru import logger
import schedule
from datetime import timezone


def parse_ts(ts_str: str) -> datetime:
    """Parse a timestamp string to a timezone-aware UTC datetime.
    
    Handles both 'Z' suffix (ISO 8601 UTC) and '+00:00' offsets that
    datetime.fromisoformat() cannot handle uniformly on Python < 3.11.
    """
    if not ts_str:
        return datetime(1970, 1, 1, tzinfo=timezone.utc)
    # Replace trailing 'Z' with '+00:00' so fromisoformat() always works
    normalised = ts_str.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalised)
    # Make timezone-aware (assume UTC if naive)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.lib.config import get_settings
from daemon.state import SyncState
from daemon.notify import notify_session_expired, notify_sync_failed


def setup_logging():
    logger.remove()
    logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="INFO", colorize=True)
    logger.add("./daemon_sync.log", rotation="10 MB", retention="30 days", level="DEBUG")


async def run_sync_cycle(state: SyncState, limit: int = None, ignore_hwm: bool = False) -> None:
    """Execute one full sync cycle."""
    settings = get_settings()
    if limit is None:
        limit = settings.sync_limit
    logger.info("=" * 50)
    logger.info(f"Starting sync cycle (message limit: {limit}, ignore_hwm: {ignore_hwm})")
    start = time.time()
    state.start_sync()

    if settings.demo_mode:
        logger.info("Demo mode is active. Simulating sync cycle...")
        import random
        await asyncio.sleep(2)
        state.finish_sync(
            messages_processed=random.randint(50, 300),
            media_downloaded=random.randint(5, 25),
            errors=0,
            duration_seconds=2.0,
            chroma_size_mb=48.3,
        )
        return

    messages_processed = 0
    media_downloaded = 0
    errors = 0
    last_error_msg = None

    try:
        # Import pipeline
        from daemon.pipeline import (
            process_text_chunk, process_image,
            process_voice_note, process_document
        )

        # Check for whatsapp-web.js based capture
        logger.info("Launching Node.js capture client to export messages...")
        capture_script = Path(__file__).parent / "capture.js"
        
        try:
            import os
            env = os.environ.copy()
            env["SYNC_LIMIT"] = str(limit)
            if ignore_hwm:
                env["IGNORE_HWM"] = "true"
            proc = await asyncio.create_subprocess_exec(
                "node", str(capture_script),
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # Wait for the subprocess to finish
            stdout, stderr = await proc.communicate()
            if proc.returncode == 0:
                logger.info("Node.js capture client completed successfully.")
                if stdout:
                    logger.debug(f"Capture stdout:\n{stdout.decode()}")
            else:
                err_msg = f"Node.js capture client failed with return code {proc.returncode}"
                decoded_stderr = stderr.decode().strip() if stderr else ""
                decoded_stdout = stdout.decode().strip() if stdout else ""
                if "Authentication timeout" in decoded_stderr or "Authentication timeout" in decoded_stdout or \
                   "Authentication required" in decoded_stderr or "Authentication required" in decoded_stdout:
                    err_msg = "WhatsApp authentication required. Please scan the QR code to log in."
                elif decoded_stderr:
                    err_msg += f": {decoded_stderr}"
                elif decoded_stdout:
                    err_msg += f": {decoded_stdout}"
                
                logger.error(err_msg)
                last_error_msg = err_msg
                errors += 1
        except Exception as proc_err:
            err_msg = f"Failed to spawn Node.js capture client: {proc_err}"
            logger.error(err_msg)
            last_error_msg = err_msg
            errors += 1
        
        export_file = Path("./whatsapp_export.json")
        if export_file.exists():
            import json
            data = json.loads(export_file.read_text())
            chats = data.get("chats", [])
            
            for chat in chats:
                chat_name = chat.get("name", "Unknown")
                chat_type = chat.get("type", "group")
                messages = chat.get("messages", [])
                
                # Filter to messages after high-water mark
                # Ensure HWM is timezone-aware for comparison with 'Z'-suffixed timestamps
                hwm = state.high_water_mark if not ignore_hwm else None
                if hwm:
                    # Make HWM timezone-aware if it isn't already
                    if hwm.tzinfo is None:
                        hwm = hwm.replace(tzinfo=timezone.utc)
                    messages = [
                        m for m in messages
                        if parse_ts(m.get("timestamp", "1970-01-01")) > hwm
                    ]
                
                # Group text messages into time windows (5 min)
                text_window = []
                window_start = None
                
                for msg in sorted(messages, key=lambda m: m.get("timestamp", "")):
                    msg_type = msg.get("type", "text")
                    ts = msg.get("timestamp", datetime.now(tz=timezone.utc).isoformat())
                    ts_dt = parse_ts(ts)
                    
                    if msg_type == "text" or msg_type == "chat":
                        if window_start is None:
                            window_start = ts_dt
                        if (ts_dt - window_start).seconds > 300:  # 5 min window
                            if text_window:
                                ok = await process_text_chunk(text_window, chat_name, chat_type)
                                if ok: messages_processed += len(text_window)
                                else: errors += 1
                            text_window = [msg]
                            window_start = ts_dt
                        else:
                            text_window.append(msg)
                        state.update_high_water_mark(ts_dt)
                    
                    elif msg_type == "image":
                        if text_window:
                            ok = await process_text_chunk(text_window, chat_name, chat_type)
                            if ok: messages_processed += len(text_window)
                            text_window = []; window_start = None
                        media_path = Path(msg.get("media_path", ""))
                        if media_path.exists():
                            ok = await process_image(media_path, msg.get("sender",""), chat_name, chat_type, ts, msg.get("caption",""))
                            if ok: media_downloaded += 1
                            else: errors += 1
                        state.update_high_water_mark(ts_dt)
                    
                    elif msg_type in ("audio", "ptt"):  # voice notes
                        if text_window:
                            ok = await process_text_chunk(text_window, chat_name, chat_type)
                            if ok: messages_processed += len(text_window)
                            text_window = []; window_start = None
                        media_path = Path(msg.get("media_path", ""))
                        if media_path.exists():
                            ok = await process_voice_note(media_path, msg.get("sender",""), chat_name, chat_type, ts)
                            if ok: media_downloaded += 1
                            else: errors += 1
                        state.update_high_water_mark(ts_dt)
                    
                    elif msg_type == "document":
                        if text_window:
                            ok = await process_text_chunk(text_window, chat_name, chat_type)
                            if ok: messages_processed += len(text_window)
                            text_window = []; window_start = None
                        media_path = Path(msg.get("media_path", ""))
                        if media_path.exists():
                            ok = await process_document(media_path, msg.get("sender",""), chat_name, chat_type, ts)
                            if ok: media_downloaded += 1
                            else: errors += 1
                        state.update_high_water_mark(ts_dt)
                
                # Flush remaining text window
                if text_window:
                    ok = await process_text_chunk(text_window, chat_name, chat_type)
                    if ok: messages_processed += len(text_window)
                    else: errors += 1
            
            # Archive the processed export with a timestamp to preserve data versioning
            exports_dir = Path("./exports")
            exports_dir.mkdir(exist_ok=True)
            timestamp_str = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
            archive_path = exports_dir / f"whatsapp_export_{timestamp_str}.json"
            export_file.rename(archive_path)
            logger.info(f"Archived delta export to {archive_path}")

            # Upload updated ChromaDB database to Google Drive
            if not settings.demo_mode:
                from app.lib.drive import sync_chroma_to_drive
                logger.info("Uploading updated ChromaDB to Google Drive...")
                sync_chroma_to_drive()
        else:
            err_msg = "No whatsapp_export.json found. Run the Node.js whatsapp-web.js capture script first."
            logger.info(err_msg)
            logger.info("See README.md for setup instructions.")
            if not last_error_msg:
                last_error_msg = err_msg

    except Exception as e:
        err_msg = f"Sync cycle error: {e}"
        logger.error(err_msg)
        last_error_msg = err_msg
        errors += 1
        notify_sync_failed(str(e))

    duration = time.time() - start
    
    # Calculate chroma DB size
    chroma_path = Path(settings.chroma_db_path)
    chroma_size = sum(f.stat().st_size for f in chroma_path.rglob('*') if f.is_file()) / (1024*1024) if chroma_path.exists() else 0
    
    state.finish_sync(
        messages_processed=messages_processed,
        media_downloaded=media_downloaded,
        errors=errors,
        duration_seconds=duration,
        chroma_size_mb=round(chroma_size, 2),
        last_error=last_error_msg,
    )
    logger.info(f"Sync complete: {messages_processed} messages, {media_downloaded} media, {errors} errors in {duration:.1f}s")


def run_sync_wrapper(state: SyncState, limit: int = None, ignore_hwm: bool = False):
    asyncio.run(run_sync_cycle(state, limit=limit, ignore_hwm=ignore_hwm))


def main():
    setup_logging()
    settings = get_settings()
    state = SyncState(settings.high_water_mark_path)
    
    logger.info("Archive Lens Sync Daemon starting...")
    logger.info(f"Scheduled daily at {settings.sync_hour:02d}:{settings.sync_minute:02d}")
    
    # Schedule daily sync
    schedule.every().day.at(f"{settings.sync_hour:02d}:{settings.sync_minute:02d}").do(
        run_sync_wrapper, state=state
    )
    
    # Also check for manual trigger file
    trigger_file = Path("./sync_trigger")
    
    logger.info("Daemon running. Press Ctrl+C to stop.")
    logger.info(f"To manually trigger a sync: touch ./sync_trigger  OR use the web app Settings page")
    
    while True:
        schedule.run_pending()
        # Check for manual trigger
        if trigger_file.exists():
            logger.info("Manual sync trigger detected")
            trigger_file.unlink()
            run_sync_wrapper(state)
        time.sleep(30)  # Check every 30 seconds


if __name__ == "__main__":
    main()
