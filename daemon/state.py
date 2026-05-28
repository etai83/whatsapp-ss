"""High-water mark persistence for resumable syncing."""
import json
from pathlib import Path
from datetime import datetime, timezone
from loguru import logger


class SyncState:
    def __init__(self, state_path: str = "./daemon_state.json"):
        self.path = Path(state_path)
        self._state: dict = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text())
            except Exception as e:
                logger.warning(f"Could not load state file: {e}")
        return {
            "last_sync": None,
            "status": "never_run",
            "messages_processed": 0,
            "media_downloaded": 0,
            "errors": 0,
            "duration_seconds": 0,
            "next_sync": None,
            "chroma_size_mb": 0,
            "high_water_mark": None,  # ISO timestamp of last synced message
            "last_error": None,
        }

    def save(self) -> None:
        self.path.write_text(json.dumps(self._state, indent=2, default=str))

    @property
    def high_water_mark(self) -> datetime | None:
        val = self._state.get("high_water_mark")
        if val:
            try:
                # Normalise 'Z' suffix so fromisoformat() always works
                dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
                # Ensure timezone-aware (UTC)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            except Exception:
                return None
        return None

    def update_high_water_mark(self, ts: datetime) -> None:
        # Normalise ts to be timezone-aware before comparing
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        current = self.high_water_mark
        if current is None or ts > current:
            self._state["high_water_mark"] = ts.isoformat()

    def start_sync(self) -> None:
        self._state["status"] = "running"
        self._state["last_sync_start"] = datetime.now().isoformat()
        self._state["errors"] = 0
        self._state["messages_processed"] = 0
        self._state["media_downloaded"] = 0
        self.save()

    def finish_sync(
        self,
        messages_processed: int,
        media_downloaded: int,
        errors: int,
        duration_seconds: float,
        chroma_size_mb: float = 0,
        last_error: str | None = None,
    ) -> None:
        from datetime import timedelta
        self._state.update({
            "last_sync": datetime.now().isoformat(),
            "status": "success" if errors == 0 else "error",
            "messages_processed": messages_processed,
            "media_downloaded": media_downloaded,
            "errors": errors,
            "duration_seconds": round(duration_seconds, 1),
            "chroma_size_mb": chroma_size_mb,
            "last_error": last_error,
        })
        self.save()

    def increment_errors(self) -> None:
        self._state["errors"] = self._state.get("errors", 0) + 1
        self.save()

    def to_dict(self) -> dict:
        return dict(self._state)
