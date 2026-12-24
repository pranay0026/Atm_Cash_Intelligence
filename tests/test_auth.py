
from fastapi.testclient import TestClient

from src.api.auth import _failed_attempts
from src.api.main import app


def _enable_auth(monkeypatch):
    _failed_attempts.clear()
    monkeypatch.setenv("APP_USERNAME", "test_user")
    monkeypatch.setenv("APP_PASSWORD", "test_pass_123")
    monkeypatch.setenv("APP_SESSION_SECRET", "unit-test-secret-key")


def test_unauthenticated_redirects_and_blocks_api(monkeypatch):
    _enable_auth(monkeypatch)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/login").status_code == 200

        r_home = client.get("/", follow_redirects=False)
        assert r_home.status_code == 302
        assert r_home.headers["location"] == "/login"

        r_docs = client.get("/docs", follow_redirects=False)
        assert r_docs.status_code == 302

        assert client.get("/api/sample-atm").status_code == 401
        assert client.get("/api/insights").status_code == 401
        assert client.get("/static/app.js").status_code == 401
        assert client.post("/api/daily-plan", json={}).status_code == 401
        assert client.post("/predict", json={}).status_code == 401
        assert client.post("/recommend-replenishment", json={}).status_code == 401


def test_login_session_access_and_logout(monkeypatch):
    _enable_auth(monkeypatch)
    with TestClient(app) as client:
        r_bad = client.post(
            "/api/login",
            json={"username": "test_user", "password": "wrong"},
        )
        assert r_bad.status_code == 401

        r_ok = client.post(
            "/api/login",
            json={"username": "test_user", "password": "test_pass_123"},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["authenticated"] is True
        assert "atm_intel_session" in r_ok.cookies

        assert client.get("/").status_code == 200
        assert client.get("/api/me").json()["username"] == "test_user"
        assert client.get("/api/sample-atm").status_code == 200
        assert client.get("/api/insights").status_code == 200

        # Tampered cookie must be rejected
        client.cookies.set("atm_intel_session", "invalid.token")
        assert client.get("/api/insights").status_code == 401

        # Logout clears session
        assert client.post("/api/logout").status_code == 200
        assert client.get("/api/insights").status_code == 401


def test_basic_auth_header_for_api(monkeypatch):
    _enable_auth(monkeypatch)
    with TestClient(app) as client:
        r = client.get("/api/insights", auth=("test_user", "test_pass_123"))
        assert r.status_code == 200
        r_bad = client.get("/api/insights", auth=("test_user", "nope"))
        assert r_bad.status_code == 401
