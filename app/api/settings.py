"""Settings endpoints."""
from fastapi import APIRouter, Depends
from ..lib.auth import require_auth
from ..lib.config import get_settings
from ..lib.demo_data import DEMO_SETTINGS
import json
from pathlib import Path

router = APIRouter(prefix="/api/settings", tags=["settings"])
SETTINGS_FILE = Path("./settings.json")


def _load_settings() -> dict:
    defaults = {
        "llm_backend": get_settings().llm_backend,
        "gemini_api_key": get_settings().gemini_api_key,
        "ollama_model": get_settings().ollama_model,
        "ollama_base_url": get_settings().ollama_base_url,
        "drive_sync_enabled": bool(get_settings().google_drive_folder_id),
        "drive_folder_id": get_settings().google_drive_folder_id,
        "sync_hour": get_settings().sync_hour,
        "sync_minute": get_settings().sync_minute,
        "sync_limit": get_settings().sync_limit,
        "include_groups": True,
        "include_individuals": True,
        "dark_mode": False,
    }
    if SETTINGS_FILE.exists():
        stored = json.loads(SETTINGS_FILE.read_text())
        defaults.update({k: v for k, v in stored.items() if k != "pin_hash"})
    return defaults


def _save_settings(updates: dict) -> dict:
    current = {}
    if SETTINGS_FILE.exists():
        current = json.loads(SETTINGS_FILE.read_text())
    current.update(updates)
    SETTINGS_FILE.write_text(json.dumps(current, indent=2))
    
    # Reload settings in memory
    from ..lib.config import load_settings_from_json
    load_settings_from_json(get_settings())
    
    return _load_settings()


@router.get("")
async def get_settings_endpoint(_: None = Depends(require_auth)):
    app_settings = get_settings()
    if app_settings.demo_mode:
        return DEMO_SETTINGS
    return _load_settings()


@router.patch("")
async def update_settings(updates: dict, _: None = Depends(require_auth)):
    app_settings = get_settings()
    if app_settings.demo_mode:
        return {**DEMO_SETTINGS, **updates}
    return _save_settings(updates)
