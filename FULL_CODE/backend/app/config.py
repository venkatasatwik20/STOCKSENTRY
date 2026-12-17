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

  R1 detector data and sign-in (added for the R1 merge):
    STOCKSENTRY_JWT_SECRET       secret for signing sign-in tokens (required in production, >= 32 chars)
    STOCKSENTRY_TOKEN_MINUTES    sign-in token lifetime in minutes (default 480)
    STOCKSENTRY_PUBLIC_READ      true | false  allow reading lists and charts without signing in
                                 (default: true in development, false in production)
    STOCKSENTRY_ADMIN_EMAIL      first admin account, created at start-up if no user exists
    STOCKSENTRY_ADMIN_PASSWORD   its password (>= 12 chars); never commit it
    STOCKSENTRY_R1_BUNDLE        folder with the R1 serving bundle (default backend/r1_bundle)
    STOCKSENTRY_LOAD_R1          true | false  load the R1 bundle into an empty database at start-up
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
    jwt_secret: str = ""
    token_minutes: int = 480
    public_read: bool = True
    admin_email: str = ""
    admin_password: str = ""
    r1_bundle: Path = BACKEND_DIR / "r1_bundle"
    load_r1: bool = True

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
    if db_url.startswith("postgres://"):  # the form some hosts hand out; SQLAlchemy wants the driver name
        db_url = "postgresql+psycopg://" + db_url.removeprefix("postgres://")
    elif db_url.startswith("postgresql://"):
        db_url = "postgresql+psycopg://" + db_url.removeprefix("postgresql://")
    if not (db_url.startswith("sqlite:///") or db_url.startswith("postgresql+psycopg://")):
        raise ConfigError("STOCKSENTRY_DB_URL must be a SQLite URL (sqlite:///...) or a PostgreSQL URL (postgresql://...)")

    jwt_secret = environ.get("STOCKSENTRY_JWT_SECRET") or ""
    if production and len(jwt_secret) < 32:
        raise ConfigError("STOCKSENTRY_JWT_SECRET must be set to a random value of at least 32 characters in production.")
    if not jwt_secret:
        # Development and tests only: a fresh random secret per start (tokens expire on restart).
        import secrets
        jwt_secret = secrets.token_urlsafe(48)
    try:
        token_minutes = int(environ.get("STOCKSENTRY_TOKEN_MINUTES") or 480)
    except ValueError:
        raise ConfigError("STOCKSENTRY_TOKEN_MINUTES must be a whole number of minutes.") from None
    if not 5 <= token_minutes <= 7 * 24 * 60:
        raise ConfigError("STOCKSENTRY_TOKEN_MINUTES must be between 5 and 10080.")
    admin_email = (environ.get("STOCKSENTRY_ADMIN_EMAIL") or "").strip().lower()
    admin_password = environ.get("STOCKSENTRY_ADMIN_PASSWORD") or ""
    if admin_email and len(admin_password) < 12:
        raise ConfigError("STOCKSENTRY_ADMIN_PASSWORD must be at least 12 characters.")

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
        jwt_secret=jwt_secret,
        token_minutes=token_minutes,
        public_read=env_bool(environ, "STOCKSENTRY_PUBLIC_READ", not production),
        admin_email=admin_email,
        admin_password=admin_password,
        r1_bundle=Path(environ.get("STOCKSENTRY_R1_BUNDLE") or BACKEND_DIR / "r1_bundle").resolve(),
        load_r1=env_bool(environ, "STOCKSENTRY_LOAD_R1", True),
    )


settings = load_settings()
