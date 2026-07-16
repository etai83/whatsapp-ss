import pytest
from unittest.mock import Mock, patch
from fastapi import HTTPException, Request

from app.lib import config as app_config
from app.lib import auth as app_auth


@pytest.fixture(autouse=True)
def setup_settings_test():
    # Backup original settings
    orig_settings = app_config._settings

    # Set up test settings
    app_config._settings = app_config.Settings(
        DEMO_MODE=False,
        SECRET_KEY="test-secret-key-that-is-very-long-and-secure-123456",
        PIN_HASH=""
    )

    yield

    # Restore original settings
    app_config._settings = orig_settings


def test_hash_pin_and_verify_pin():
    pin = "1234"

    # Test hashing
    hashed = app_auth.hash_pin(pin)
    assert hashed != pin
    assert len(hashed) > 0

    # Test valid pin verification
    assert app_auth.verify_pin(pin, hashed) is True

    # Test invalid pin verification
    assert app_auth.verify_pin("wrong_pin", hashed) is False

    # Test verification with empty/None hash
    assert app_auth.verify_pin(pin, "") is False
    assert app_auth.verify_pin(pin, None) is False


def test_session_token_lifecycle():
    with patch("time.time") as mock_time:
        # Freeze time at an arbitrary timestamp
        base_time = 1700000000.0
        mock_time.return_value = base_time

        # Create token
        token = app_auth.create_session_token()
        assert isinstance(token, str)
        assert len(token) > 0

        # Validate token immediately
        assert app_auth.validate_session_token(token) is True

        # Validate token within max age (e.g., 10 hours later)
        mock_time.return_value = base_time + 36000.0
        assert app_auth.validate_session_token(token) is True

        # Validate token exactly at max age (24 hours)
        mock_time.return_value = base_time + 86400.0
        assert app_auth.validate_session_token(token) is True

        # Validate token after max age (e.g., 25 hours later)
        mock_time.return_value = base_time + 90000.0
        assert app_auth.validate_session_token(token) is False


def test_validate_invalid_or_modified_tokens():
    # Test with completely fake/invalid token
    assert app_auth.validate_session_token("invalid-token-string") is False

    # Test with None or empty token
    assert app_auth.validate_session_token("") is False
    assert app_auth.validate_session_token(None) is False

    # Test token modification
    token = app_auth.create_session_token()
    modified_token = token[:-5] + "xxxxx"
    assert app_auth.validate_session_token(modified_token) is False


def test_require_auth_dependency_demo_mode():
    # In Demo Mode, auth is always bypassed, even with missing or invalid token
    app_config.get_settings().demo_mode = True

    mock_request = Mock(spec=Request)
    mock_request.cookies = {}

    # Should succeed without raising an exception
    assert app_auth.require_auth(mock_request) is None


def test_require_auth_dependency_non_demo_mode_success():
    # In non-demo mode, valid token in cookie should succeed
    app_config.get_settings().demo_mode = False

    valid_token = app_auth.create_session_token()
    mock_request = Mock(spec=Request)
    mock_request.cookies = {app_auth.SESSION_COOKIE: valid_token}

    # Should succeed without raising any exception
    assert app_auth.require_auth(mock_request) is None


def test_require_auth_dependency_non_demo_mode_missing_cookie():
    # In non-demo mode, missing cookie should raise 401 HTTPException
    app_config.get_settings().demo_mode = False

    mock_request = Mock(spec=Request)
    mock_request.cookies = {}

    with pytest.raises(HTTPException) as exc_info:
        app_auth.require_auth(mock_request)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Not authenticated"


def test_require_auth_dependency_non_demo_mode_invalid_token():
    # In non-demo mode, invalid token in cookie should raise 401 HTTPException
    app_config.get_settings().demo_mode = False

    mock_request = Mock(spec=Request)
    mock_request.cookies = {app_auth.SESSION_COOKIE: "invalid_session_token"}

    with pytest.raises(HTTPException) as exc_info:
        app_auth.require_auth(mock_request)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Not authenticated"
