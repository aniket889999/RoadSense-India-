"""Optional access control: one shared access key for the whole API, and an ANPR rate limit.

Both are OFF unless configured, so the local demonstration behaves exactly as before.

* ``ROADSENSE_API_KEY`` set (non-empty) -> every request except health checks and sign-in needs
  either the ``X-API-Key`` header (scripts) or the sign-in cookie (browser); otherwise HTTP 401.
  The browser exchanges the key for a signed, expiring, HttpOnly cookie, so the key is never
  stored in a web bundle or readable by page scripts.
* ``ROADSENSE_ANPR_RATE_LIMIT_PER_MINUTE`` set to a positive integer -> at most that many
  requests per client address per rolling 60 s; otherwise HTTP 429 with ``Retry-After``.
  The limiter is in-process memory: per worker process, reset on restart, not shared
  across instances. It is not a substitute for a gateway in a real deployment.

This is one shared key, not user accounts: reviewer names stay self-stated. The key, uploaded
bytes and plate text are never logged.
"""

from __future__ import annotations

from collections import deque
import hashlib
import hmac
import math
import os
import threading
import time
from typing import Callable, Deque, Dict

from fastapi import HTTPException, Request
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse

ENV_API_KEY = "ROADSENSE_API_KEY"
ENV_RATE_LIMIT = "ROADSENSE_ANPR_RATE_LIMIT_PER_MINUTE"
API_KEY_HEADER = "X-API-Key"
SESSION_COOKIE = "roadsense_session"
SESSION_SECONDS = 12 * 3600
LOGIN_ATTEMPTS_PER_MINUTE = 5
OPEN_PREFIXES = ("/health", "/api/v1/health", "/api/v1/auth/")
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")
WINDOW_SECONDS = 60.0
MAX_TRACKED_CLIENTS = 10_000


class SlidingWindowLimiter:
    """Thread-safe per-client rolling-window counter with bounded memory."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, client: str, limit: int) -> float | None:
        """Record a hit; return ``None`` if allowed, else seconds until the next slot."""
        now = self._clock()
        with self._lock:
            hits = self._hits.get(client)
            if hits is None:
                if len(self._hits) >= MAX_TRACKED_CLIENTS:
                    self._evict(now)
                hits = self._hits.setdefault(client, deque())
            while hits and now - hits[0] >= WINDOW_SECONDS:
                hits.popleft()
            if len(hits) >= limit:
                return max(0.0, WINDOW_SECONDS - (now - hits[0]))
            hits.append(now)
            return None

    def _evict(self, now: float) -> None:
        for key in [k for k, v in self._hits.items() if not v or now - v[-1] >= WINDOW_SECONDS]:
            del self._hits[key]
        if len(self._hits) >= MAX_TRACKED_CLIENTS:  # still full: drop the oldest-active client
            del self._hits[min(self._hits, key=lambda k: self._hits[k][-1])]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()
login_limiter = SlidingWindowLimiter()


def access_key() -> str:
    return os.environ.get(ENV_API_KEY, "")


def key_matches(supplied: str) -> bool:
    return bool(access_key()) and hmac.compare_digest(supplied.encode("utf-8"), access_key().encode("utf-8"))


def _signature(expires: int) -> str:
    return hmac.new(access_key().encode("utf-8"), f"roadsense-session:{expires}".encode(), hashlib.sha256).hexdigest()


def issue_session(now: float | None = None) -> str:
    expires = int(time.time() if now is None else now) + SESSION_SECONDS
    return f"{expires}.{_signature(expires)}"


def session_valid(value: str, now: float | None = None) -> bool:
    """A cookie signed with the current key that has not expired. Changing the key ends every session."""
    expires, _, signature = value.partition(".")
    if not access_key() or not (expires.isascii() and expires.isdigit()):
        return False
    if int(expires) <= (time.time() if now is None else now):
        return False
    return hmac.compare_digest(signature.encode("utf-8"), _signature(int(expires)).encode("utf-8"))


def _trusted_origin(connection: HTTPConnection, origins) -> bool:
    """A cookie is sent by the browser on its own, so writes must come from this app's own pages."""
    origin = connection.headers.get("origin")
    if origin is None:
        return True
    return origin in origins or origin.split("://", 1)[-1] == connection.headers.get("host")


class AccessMiddleware:
    """Require the access key or sign-in cookie on HTTP and WebSocket requests."""

    def __init__(self, app, allowed_origins=()) -> None:
        self.app = app
        self.allowed_origins = tuple(allowed_origins)

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket") or not access_key():
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        method = scope.get("method", "GET")
        if method == "OPTIONS" or (scope["type"] == "http" and path.startswith(OPEN_PREFIXES)):
            return await self.app(scope, receive, send)
        connection = HTTPConnection(scope)
        if key_matches(connection.headers.get(API_KEY_HEADER, "")):
            return await self.app(scope, receive, send)
        if session_valid(connection.cookies.get(SESSION_COOKIE, "")) and (
            (scope["type"] == "http" and method in SAFE_METHODS) or _trusted_origin(connection, self.allowed_origins)
        ):
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        response = JSONResponse({"detail": "Sign in, or send a valid X-API-Key header."}, status_code=401,
                                headers={"WWW-Authenticate": "ApiKey"})
        return await response(scope, receive, send)


def _rate_limit() -> int:
    raw = os.environ.get(ENV_RATE_LIMIT, "").strip()
    if not raw:
        return 0
    try:
        value = int(raw)
    except ValueError as exc:
        raise HTTPException(status_code=500, detail="ANPR rate-limit configuration is invalid.") from exc
    if value < 0:
        raise HTTPException(status_code=500, detail="ANPR rate-limit configuration is invalid.")
    return value


async def require_anpr_access(request: Request) -> None:
    """FastAPI dependency: enforce the optional API key, then the optional rate limit."""
    if access_key():
        if not (key_matches(request.headers.get(API_KEY_HEADER, ""))
                or session_valid(request.cookies.get(SESSION_COOKIE, ""))):
            raise HTTPException(status_code=401, detail="A valid X-API-Key header is required.",
                                headers={"WWW-Authenticate": "ApiKey"})
    limit = _rate_limit()
    if limit:
        client = request.client.host if request.client else "unknown"
        wait = limiter.check(client, limit)
        if wait is not None:
            raise HTTPException(status_code=429, detail="Too many ANPR requests; retry later.",
                                headers={"Retry-After": str(max(1, math.ceil(wait)))})
