"""Application configuration, read once from environment variables and validated.

STOCKSENTRY holds no API keys or passwords: every setting here is a plain
switch or location. Invalid values stop the server at start-up with a clear
message instead of silently falling back to an unsafe default.

    STOCKSENTRY_ENV              development (default) | production | test
    STOCKSENTRY_DB_URL           SQLite URL (default: backend/stocksentry.db)
    STOCKSENTRY_SEED_DEMO        true | false  load synthetic data into an empty database
    STOCKSENTRY_DEMO_CONTROLS    true | false  allow "Restore demo data" / "Clear data"
    STOCKSENTRY_CORS_ORIGINS     comma-separated origins allowed to call the API cross-origin
    STOCKSENTRY_RATE_LIMIT       true | false  per-client request limits (default true)
    STOCKSENTRY_API_DOCS         true | false  expose /docs (default: on in development only)
    STOCKSENTRY_STATIC_DIR       folder with the built React app
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENVIRONMENTS = ("development", "production", "test")
DEV_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"


class ConfigError(RuntimeError):
    """A configuration value is missing or unsafe. Raised at start-up."""


@dataclass(frozen=True)
class Settings:
    env: str
    db_url: str
    seed_demo: bool
    demo_controls: bool
    cors_origins: tuple[str, ...]
    rate_limit: bool
    api_docs: bool
    static_dir: Path

    @property
    def is_production(self) -> bool:
        return self.env == "production"


def env_bool(environ: Mapping[str, str], name: str, default: bool) -> bool:
    raw = environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    value = raw.strip().lower()
    if value in ("true", "1", "yes", "on"):
        return True
    if value in ("false", "0", "no", "off"):
        return False
    raise ConfigError(f"{name} must be true or false, got {raw!r}.")


def _origins(raw: str, production: bool) -> tuple[str, ...]:
    origins = []
    for origin in (o.strip().rstrip("/") for o in raw.split(",")):
        if not origin:
            continue
        if origin == "*":
            raise ConfigError("STOCKSENTRY_CORS_ORIGINS cannot be '*'. List the exact frontend origins.")
        parsed = urlparse(origin)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.path or parsed.query:
            raise ConfigError(f"STOCKSENTRY_CORS_ORIGINS has an invalid origin {origin!r}. Use e.g. https://example.com")
        if production and parsed.scheme != "https":
            raise ConfigError(f"In production every CORS origin must use https (got {origin!r}).")
        origins.append(origin)
    return tuple(origins)


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    environ = os.environ if environ is None else environ
    env = (environ.get("STOCKSENTRY_ENV") or "development").strip().lower()
    if env not in ENVIRONMENTS:
        raise ConfigError(f"STOCKSENTRY_ENV must be one of {', '.join(ENVIRONMENTS)}, got {env!r}.")
    production = env == "production"

    db_url = environ.get("STOCKSENTRY_DB_URL") or f"sqlite:///{BACKEND_DIR / 'stocksentry.db'}"
    if not db_url.startswith("sqlite:///"):
        raise ConfigError("STOCKSENTRY_DB_URL must be a SQLite URL starting with sqlite:///")

    # Same-origin requests need no CORS at all, so production allows none by default.
    cors_raw = environ.get("STOCKSENTRY_CORS_ORIGINS")
    if cors_raw is None:
        cors_raw = "" if production else DEV_ORIGINS

    static_default = BACKEND_DIR.parent / "frontend" / "dist"
    return Settings(
        env=env,
        db_url=db_url,
        seed_demo=env_bool(environ, "STOCKSENTRY_SEED_DEMO", True),
        demo_controls=env_bool(environ, "STOCKSENTRY_DEMO_CONTROLS", True),
        cors_origins=_origins(cors_raw, production),
        rate_limit=env_bool(environ, "STOCKSENTRY_RATE_LIMIT", True),
        api_docs=env_bool(environ, "STOCKSENTRY_API_DOCS", not production),
        static_dir=Path(environ.get("STOCKSENTRY_STATIC_DIR") or static_default).resolve(),
    )


settings = load_settings()
