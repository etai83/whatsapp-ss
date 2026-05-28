"""Auth endpoints: login and logout."""
from fastapi import APIRouter, Response, Request, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from ..lib.auth import (
    verify_pin, create_session_token, SESSION_COOKIE, SESSION_MAX_AGE, hash_pin
)
from ..lib.config import get_settings
import json
from pathlib import Path

router = APIRouter(prefix="/api/auth", tags=["auth"])

SETTINGS_FILE = Path("./settings.json")


class LoginRequest(BaseModel):
    pin: str


class SetPINRequest(BaseModel):
    pin: str


def _load_pin_hash() -> str:
    settings = get_settings()
    if settings.pin_hash:
        return settings.pin_hash
    if SETTINGS_FILE.exists():
        data = json.loads(SETTINGS_FILE.read_text())
        return data.get("pin_hash", "")
    return ""


def _save_pin_hash(pin_hash: str) -> None:
    data = {}
    if SETTINGS_FILE.exists():
        data = json.loads(SETTINGS_FILE.read_text())
    data["pin_hash"] = pin_hash
    SETTINGS_FILE.write_text(json.dumps(data, indent=2))


@router.get("/status")
async def auth_status(request: Request):
    settings = get_settings()
    if settings.demo_mode:
        return {"authenticated": True, "demo_mode": True, "pin_set": True}
    pin_hash = _load_pin_hash()
    token = request.cookies.get(SESSION_COOKIE)
    from ..lib.auth import validate_session_token
    authenticated = bool(token and validate_session_token(token))
    return {"authenticated": authenticated, "demo_mode": False, "pin_set": bool(pin_hash)}


@router.post("/login")
async def login(body: LoginRequest, response: Response):
    settings = get_settings()
    if settings.demo_mode:
        response.set_cookie(SESSION_COOKIE, "demo", max_age=SESSION_MAX_AGE, httponly=True, samesite="lax")
        return {"success": True}
    pin_hash = _load_pin_hash()
    if not pin_hash:
        raise HTTPException(status_code=400, detail="PIN not set. Please set a PIN first.")
    if not verify_pin(body.pin, pin_hash):
        raise HTTPException(status_code=401, detail="Incorrect PIN")
    token = create_session_token()
    response.set_cookie(
        SESSION_COOKIE, token,
        max_age=SESSION_MAX_AGE, httponly=True, samesite="lax"
    )
    return {"success": True}


@router.post("/set-pin")
async def set_pin(body: SetPINRequest):
    if len(body.pin) < 4:
        raise HTTPException(status_code=400, detail="PIN must be at least 4 characters")
    pin_hash = hash_pin(body.pin)
    _save_pin_hash(pin_hash)
    return {"success": True}


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"success": True}
