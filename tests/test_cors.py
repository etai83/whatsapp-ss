import pytest
from fastapi.testclient import TestClient
from app.main import app

def test_cors_allowed_origin():
    client = TestClient(app)

    # Test allowed origin: http://localhost:8000
    headers = {
        "Origin": "http://localhost:8000",
        "Access-Control-Request-Method": "GET",
    }
    response = client.get("/login", headers=headers)
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:8000"

def test_cors_disallowed_origin():
    client = TestClient(app)

    # Test disallowed origin: http://malicious.example.com
    headers = {
        "Origin": "http://malicious.example.com",
        "Access-Control-Request-Method": "GET",
    }
    response = client.get("/login", headers=headers)
    assert response.status_code == 200
    # The access-control-allow-origin header should NOT be present
    assert "access-control-allow-origin" not in response.headers

def test_cors_preflight_allowed():
    client = TestClient(app)

    headers = {
        "Origin": "http://localhost:8000",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "content-type",
    }
    response = client.options("/login", headers=headers)
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:8000"

def test_cors_preflight_disallowed():
    client = TestClient(app)

    headers = {
        "Origin": "http://malicious.example.com",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "content-type",
    }
    response = client.options("/login", headers=headers)
    # Disallowed CORS origins for preflight requests are rejected by Starlette CORSMiddleware
    # usually returning a 400 Bad Request or a response without CORS headers.
    assert response.status_code in (400, 200)
    assert "access-control-allow-origin" not in response.headers
