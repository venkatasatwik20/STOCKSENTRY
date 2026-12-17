"""HTTP hardening: security headers, per-client rate limits and safe error responses.

Sign-in and roles live in app/auth.py. These protections limit what any
visitor can do to the server (flooding, framing, script injection).
"""
from __future__ import annotations

import logging
import math
import re
import threading
import time
from collections import deque
from dataclasses import dataclass

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import Settings

log = logging.getLogger("stocksentry")

# ---------------------------------------------------------------------------
# Security headers
# ---------------------------------------------------------------------------
# The built React app loads only its own hashed files, so scripts are limited to
# 'self'. Inline *style attributes* are needed because React, Recharts and GSAP
# set element styles at runtime; no inline <script> is ever allowed.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])
# Swagger UI (development only) loads its files from a CDN.
DOCS_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
    "frame-ancestors 'none'"
)
PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"


def security_headers(path: str, production: bool) -> dict[str, str]:
    docs = path in ("/docs", "/redoc") or path.startswith("/docs/")
    headers = {
        "Content-Security-Policy": DOCS_CSP if docs else CSP + ("; upgrade-insecure-requests" if production else ""),
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": PERMISSIONS_POLICY,
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if production:  # browsers only honour HSTS over HTTPS, which the host provides
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if path.startswith("/api/"):
        headers["Cache-Control"] = "no-store"  # inventory data should not sit in shared caches
    return headers


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Limit:
    name: str
    requests: int
    window_seconds: int


# Sized for a person using the dashboard; well above normal use, far below a flood.
LIMITS = {
    "upload": Limit("upload", 10, 60),
    "analyse": Limit("analyse", 120, 60),
    "export": Limit("export", 30, 60),
    "write": Limit("write", 20, 60),  # settings, re-run, demo reset/clear
    "alert": Limit("alert", 120, 60),
    "login": Limit("login", 10, 300),  # 10 password attempts (sign-in or change) per 5 minutes per client
    "api": Limit("api", 600, 60),  # everything else under /api
}


def limit_for(method: str, path: str) -> Limit | None:
    if not path.startswith("/api/") or path == "/api/health":
        return None
    if path in ("/api/auth/login", "/api/auth/password") and method == "POST":
        return LIMITS["login"]
    if path == "/api/upload" and method == "POST":
        return LIMITS["upload"]
    if path == "/api/analyse" and method == "POST":
        return LIMITS["analyse"]
    if path.startswith("/api/reports/") or path.startswith("/api/sample-csv"):
        return LIMITS["export"]
    if path.startswith("/api/alerts/") and method == "PATCH":
        return LIMITS["alert"]
    if method in ("POST", "PUT", "PATCH", "DELETE"):
        return LIMITS["write"]
    return LIMITS["api"]


class RateLimiter:
    """Sliding-window counter per (client, limit), kept in memory.

    Fine for the single-process deployment STOCKSENTRY uses. Several worker
    processes would each count separately; they would need a shared store
    such as Redis instead.
    """

    MAX_KEYS = 20_000  # bounds memory if many distinct clients appear

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, client: str, limit: Limit, now: float | None = None) -> int:
        """Record a request. Returns 0 if allowed, otherwise seconds until a retry can succeed."""
        now = time.monotonic() if now is None else now
        key = (client, limit.name)
        with self._lock:
            if len(self._hits) > self.MAX_KEYS:
                self._prune(now)
            hits = self._hits.setdefault(key, deque())
            cutoff = now - limit.window_seconds
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= limit.requests:
                return max(1, math.ceil(hits[0] + limit.window_seconds - now))
            hits.append(now)
            return 0

    def _prune(self, now: float) -> None:
        longest = max(l.window_seconds for l in LIMITS.values())
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= now - longest]:
            del self._hits[key]


rate_limiter = RateLimiter()

# ---------------------------------------------------------------------------
# Paths that must never be served, even if such a file ended up in the build
# ---------------------------------------------------------------------------
BLOCKED_STATIC = re.compile(
    r"(^|/)\.|\.(db|sqlite|sqlite3|db-journal|env|py|pyc|log|bak|map|ini|cfg|toml|lock)$", re.IGNORECASE
)


def is_blocked_static_path(path: str) -> bool:
    return bool(BLOCKED_STATIC.search(path)) or ".." in path.split("/")


# ---------------------------------------------------------------------------
# Wiring
# ---------------------------------------------------------------------------
def client_key(request: Request) -> str:
    # With uvicorn --proxy-headers (see Dockerfile) this is the visitor's address
    # as reported by the hosting proxy, not the proxy's own address.
    return request.client.host if request.client else "unknown"


def install(app: FastAPI, settings: Settings) -> None:
    """Add the hardening middleware. Registered last, so it wraps everything else."""

    @app.middleware("http")
    async def harden(request: Request, call_next):
        path = request.url.path
        limit = limit_for(request.method, path) if settings.rate_limit else None
        retry_after = rate_limiter.check(client_key(request), limit) if limit else 0
        if retry_after:
            log.warning("Rate limit '%s' reached for a client on %s", limit.name, path)
            response = JSONResponse(
                status_code=429,
                content={"detail": f"Too many requests. Wait {retry_after} seconds and try again."},
                headers={"Retry-After": str(retry_after)},
            )
        else:
            try:
                response = await call_next(request)
            except Exception:  # last line of defence: log it, never show it
                log.exception("Unhandled error on %s %s", request.method, path)
                response = JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. Try again."})
        for name, value in security_headers(path, settings.is_production).items():
            response.headers.setdefault(name, value)
        return response
