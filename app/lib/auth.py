"""PIN-based authentication with signed session cookies."""
import bcrypt
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from fastapi import Request, HTTPException, status
from .config import get_settings

SESSION_COOKIE = "al_session"
SESSION_MAX_AGE = 86400  # 24 hours


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().secret_key, salt="archive-lens-auth")


def hash_pin(pin: str) -> str:
    return bcrypt.hashpw(pin.encode(), bcrypt.gensalt()).decode()


def verify_pin(pin: str, pin_hash: str) -> bool:
    if not pin_hash:
        return False
    return bcrypt.checkpw(pin.encode(), pin_hash.encode())


def create_session_token() -> str:
    return _serializer().dumps({"authenticated": True})


def validate_session_token(token: str) -> bool:
    if not token:
        return False
    try:
        _serializer().loads(token, max_age=SESSION_MAX_AGE)
        return True
    except (BadSignature, SignatureExpired, TypeError):
        return False


def require_auth(request: Request) -> None:
    """Dependency that raises 401 if session cookie is missing/invalid."""
    settings = get_settings()
    if settings.demo_mode:
        return  # No auth in demo mode
    token = request.cookies.get(SESSION_COOKIE)
    if not token or not validate_session_token(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
