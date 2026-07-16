import time
import pytest
from fastapi import Request, HTTPException, status
from itsdangerous import URLSafeTimedSerializer

from app.lib import config as app_config
from app.lib import auth as app_auth


@pytest.fixture(autouse=True)
def setup_auth_test(monkeypatch):
    # Backup original settings
    orig_settings = app_config._settings

    # Create temporary clean settings
    test_settings = app_config.Settings(
        demo_mode=False,
        secret_key="test_secret_key_for_signing_sessions_12345",
        gemini_api_key="test_key"
    )
    app_config._settings = test_settings

    yield test_settings

    # Restore original settings
    app_config._settings = orig_settings


def test_validate_session_token_valid():
    # 1. Create a valid session token
    token = app_auth.create_session_token()
    assert token is not None
    assert isinstance(token, str)

    # 2. Validate the token and assert it returns True
    is_valid = app_auth.validate_session_token(token)
    assert is_valid is True


def test_validate_session_token_invalid_malformed():
    # 1. Test empty string
    assert app_auth.validate_session_token("") is False

    # 2. Test malformed/random strings
    assert app_auth.validate_session_token("not-a-token") is False
    assert app_auth.validate_session_token("abc.def.ghi") is False


def test_validate_session_token_invalid_secret():
    # 1. Create a token signed with a different secret key
    other_serializer = URLSafeTimedSerializer("completely_different_secret_key", salt="archive-lens-auth")
    token_with_other_secret = other_serializer.dumps({"authenticated": True})

    # 2. Validate the token and assert it returns False
    is_valid = app_auth.validate_session_token(token_with_other_secret)
    assert is_valid is False


def test_validate_session_token_expired(monkeypatch):
    # 1. Get current time
    current_time = time.time()

    # Mock time.time to return a fixed start time
    monkeypatch.setattr(time, "time", lambda: current_time)

    # 2. Create session token at the start time
    token = app_auth.create_session_token()

    # 3. Verify it is initially valid
    assert app_auth.validate_session_token(token) is True

    # 4. Advance time past max age (SESSION_MAX_AGE is 86400 seconds)
    expired_time = current_time + app_auth.SESSION_MAX_AGE + 10
    monkeypatch.setattr(time, "time", lambda: expired_time)

    # 5. Verify token is now invalid (expired)
    assert app_auth.validate_session_token(token) is False


def test_pin_hashing_and_verification():
    pin = "123456"
    bad_pin = "654321"

    # 1. Hash the PIN
    hashed = app_auth.hash_pin(pin)
    assert hashed != pin
    assert len(hashed) > 0

    # 2. Verify with correct PIN
    assert app_auth.verify_pin(pin, hashed) is True

    # 3. Verify with incorrect PIN
    assert app_auth.verify_pin(bad_pin, hashed) is False

    # 4. Verify with empty hash
    assert app_auth.verify_pin(pin, "") is False


def test_require_auth_demo_mode():
    # 1. Enable demo mode
    app_config.get_settings().demo_mode = True

    # 2. Construct request with no session cookie
    request = Request(scope={"type": "http", "headers": []})

    # 3. In demo mode, require_auth should return None and not raise an exception
    assert app_auth.require_auth(request) is None


def test_require_auth_non_demo_mode():
    # Ensure demo_mode is False
    app_config.get_settings().demo_mode = False

    # 1. Request with missing session cookie
    request_missing = Request(scope={"type": "http", "headers": []})
    with pytest.raises(HTTPException) as exc_info:
        app_auth.require_auth(request_missing)
    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert exc_info.value.detail == "Not authenticated"

    # 2. Request with invalid/expired cookie
    request_invalid = Request(scope={
        "type": "http",
        "headers": [(b"cookie", f"{app_auth.SESSION_COOKIE}=invalid_token".encode())]
    })
    with pytest.raises(HTTPException) as exc_info:
        app_auth.require_auth(request_invalid)
    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert exc_info.value.detail == "Not authenticated"

    # 3. Request with valid cookie
    valid_token = app_auth.create_session_token()
    request_valid = Request(scope={
        "type": "http",
        "headers": [(b"cookie", f"{app_auth.SESSION_COOKIE}={valid_token}".encode())]
    })
    # Should not raise any exception
    assert app_auth.require_auth(request_valid) is None
