
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import defaultdict
from threading import Lock
from typing import Optional

from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse

SESSION_COOKIE_NAME = "atm_intel_session"
SESSION_TTL_SECONDS = 60 * 60 * 24  # 24 hours

# Fallback per-process secret if APP_SESSION_SECRET is not provided.
# Setting APP_SESSION_SECRET in Cloud Run keeps sessions valid across restarts.
_PROCESS_SECRET = secrets.token_hex(32)

# Simple in-memory rate limit for failed login attempts per IP.
_MAX_FAILED_ATTEMPTS = 5
_WINDOW_SECONDS = 60
_failed_attempts: dict[str, list[float]] = defaultdict(list)
_rate_lock = Lock()

# Paths that stay reachable without logging in.
_PUBLIC_EXACT_PATHS = {
    "/health",
    "/login",
    "/api/login",
    "/api/logout",
    "/static/styles.css",
    "/favicon.ico",
}

# Paths where unauthenticated browser requests redirect to /login instead of 401 JSON.
_BROWSER_REDIRECT_PATHS = {
    "/",
    "/dashboard",
    "/docs",
    "/redoc",
}


def get_configured_credentials() -> tuple[str, str]:
    username = os.getenv("APP_USERNAME", "").strip()
    password = os.getenv("APP_PASSWORD", "")
    return username, password


def is_auth_enabled() -> bool:
    username, password = get_configured_credentials()
    return bool(username and password)


def _get_signing_key() -> bytes:
    secret = os.getenv("APP_SESSION_SECRET", "").strip() or _PROCESS_SECRET
    return secret.encode("utf-8")


def _is_https(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return proto.lower() == "https"


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def check_login_rate_limit(request: Request) -> bool:
    """Return True if the request is allowed, False if rate-limited."""
    ip = _client_ip(request)
    now = time.time()
    with _rate_lock:
        recent = [t for t in _failed_attempts[ip] if now - t < _WINDOW_SECONDS]
        _failed_attempts[ip] = recent
        return len(recent) < _MAX_FAILED_ATTEMPTS


def record_failed_login(request: Request) -> None:
    ip = _client_ip(request)
    now = time.time()
    with _rate_lock:
        _failed_attempts[ip].append(now)


def clear_failed_logins(request: Request) -> None:
    ip = _client_ip(request)
    with _rate_lock:
        _failed_attempts.pop(ip, None)


def verify_credentials(username: str, password: str) -> bool:
    expected_user, expected_pass = get_configured_credentials()
    if not expected_user or not expected_pass:
        return False
    user_ok = hmac.compare_digest(username.encode("utf-8"), expected_user.encode("utf-8"))
    pass_ok = hmac.compare_digest(password.encode("utf-8"), expected_pass.encode("utf-8"))
    return user_ok and pass_ok


def create_session_token(username: str) -> str:
    payload = {
        "u": username,
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_get_signing_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: Optional[str]) -> Optional[str]:
    if not token or "." not in token:
        return None
    parts = token.split(".", 1)
    if len(parts) != 2:
        return None
    b64, sig = parts
    expected_sig = hmac.new(
        _get_signing_key(), b64.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        padding = "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(b64 + padding).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        username = str(payload.get("u", ""))
        expected_user, _ = get_configured_credentials()
        if not expected_user or not hmac.compare_digest(
            username.encode("utf-8"), expected_user.encode("utf-8")
        ):
            return None
        return username
    except Exception:
        return None


def get_authenticated_user(request: Request) -> Optional[str]:
    # 1. Check signed session cookie
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    user = verify_session_token(cookie_token)
    if user:
        return user

    # 2. Also support HTTP Basic Auth header for direct API / curl callers
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
            if ":" in decoded:
                u, p = decoded.split(":", 1)
                if verify_credentials(u, p):
                    return u
        except Exception:
            return None

    return None


def set_session_cookie(response, request: Request, username: str) -> None:
    token = create_session_token(username)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=_is_https(request),
        path="/",
    )


def clear_session_cookie(response, request: Request) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_https(request),
    )


async def auth_middleware(request: Request, call_next):
    if not is_auth_enabled():
        return await call_next(request)

    path = request.url.path
    if path in _PUBLIC_EXACT_PATHS:
        return await call_next(request)

    user = get_authenticated_user(request)
    if user:
        request.state.user = user
        return await call_next(request)

    if path in _BROWSER_REDIRECT_PATHS and request.method == "GET":
        return RedirectResponse(url="/login", status_code=302)

    return JSONResponse(
        status_code=401,
        content={"detail": "Authentication required. Please sign in."},
        headers={"WWW-Authenticate": "Basic realm=\"ATM Cash Intelligence\""},
    )
