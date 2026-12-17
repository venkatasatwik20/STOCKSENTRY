"""STOCKSENTRY API entry point.

Run from the backend folder:  uvicorn app.main:app --reload --port 8000
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException

from app import security
from app.config import settings
from app.database import SessionLocal, init_db
from app.models import AnalysisRun
from app.routes import alerts, dashboard, inventory, reports
from app.routes import auth as auth_routes
from app.routes import r1
from app.services.demo import load_demo

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("stocksentry")

# JSON requests are tiny; only the CSV upload route allows a larger body (set on that route).
MAX_JSON_BODY_BYTES = 64 * 1024


@asynccontextmanager
async def lifespan(_app: FastAPI):
    log.info("Starting STOCKSENTRY in %s mode", settings.env)
    init_db()
    if settings.is_production and settings.db_url.startswith("sqlite"):
        log.warning("Running on SQLite in production: on hosts with a temporary disk (Render free), shelf checks, "
                    "stock entries and accounts are lost at every restart. Set STOCKSENTRY_DB_URL to PostgreSQL.")
    if settings.load_r1:
        from app.services.r1_bundle import ensure_loaded
        ensure_loaded()
    with SessionLocal() as db:
        from app.auth import bootstrap_admin
        bootstrap_admin(db)
    # First start: load the synthetic demo so nobody meets an empty dashboard.
    # Set STOCKSENTRY_SEED_DEMO=false to start empty instead.
    if settings.seed_demo:
        with SessionLocal() as db:
            if db.query(AnalysisRun).first() is None:
                load_demo(db)
                log.info("Loaded synthetic demo data")
    yield


app = FastAPI(
    title="STOCKSENTRY API",
    version="1.0.0",
    lifespan=lifespan,
    debug=False,  # never send stack traces to the browser
    docs_url="/docs" if settings.api_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.api_docs else None,

)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST", "PUT", "PATCH"],
        allow_headers=["Content-Type", "Authorization"],
        allow_credentials=False,
        max_age=600,
    )


MAX_UPLOAD_REQUEST_BYTES = 2 * 1024 * 1024 + 256 * 1024  # the 2 MB file plus form overhead


@app.middleware("http")
async def limit_upload_size(request: Request, call_next):
    """Refuse oversized bodies from the declared size, with a readable message.

    Bodies sent without a declared size are still cut off while streaming by
    FastAPI's max_body_size limit.
    """
    declared = request.headers.get("content-length")
    if declared and declared.isdigit():
        limit = MAX_UPLOAD_REQUEST_BYTES if request.url.path == "/api/upload" else MAX_JSON_BODY_BYTES
        if int(declared) > limit:
            message = (
                "The file is larger than 2 MB. Split it into smaller snapshots."
                if request.url.path == "/api/upload"
                else "The request is too large."
            )
            return JSONResponse(status_code=413, content={"detail": message})
    return await call_next(request)


security.install(app, settings)  # registered last, so it wraps every response above


@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, exc: RequestValidationError):
    """Turn Pydantic's technical errors into one readable sentence (never echoing the input)."""
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(p) for p in first.get("loc", [])[1:]) or "request"
    return JSONResponse(status_code=422, content={"detail": f"Invalid value for {field[:60]}: {first.get('msg', 'check the input')}."})


@app.exception_handler(HTTPException)
async def http_error_handler(_request: Request, exc: HTTPException):
    if exc.status_code == 413:
        return JSONResponse(status_code=413, content={"detail": "The request is too large."})
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=exc.headers)


@app.exception_handler(Exception)
async def unexpected_handler(_request: Request, exc: Exception):
    log.exception("Unhandled error", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. Try again."})


@app.get("/api/health")
def health():
    return {"status": "ok"}


# Streaming body limits per route group: also enforced for bodies sent without a
# Content-Length header. The upload route sets its own, larger limit.
for router in (inventory.router, alerts.router, dashboard.router, reports.router, auth_routes.router, r1.router):
    app.include_router(router, max_body_size=MAX_JSON_BODY_BYTES)


# ---------------------------------------------------------------------------
# Production: serve the built React app from the same server, so the whole
# product is one service with one URL. During development Vite serves the
# frontend instead and this block does nothing (the dist folder is absent).
# ---------------------------------------------------------------------------
STATIC_DIR = settings.static_dir

if (STATIC_DIR / "index.html").exists():
    log.info("Serving frontend from %s", STATIC_DIR)

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            return JSONResponse(status_code=404, content={"detail": "Not found."})
        # Never serve dot-files, databases, source maps, logs or source code, even
        # if one were copied into the build folder by mistake.
        if security.is_blocked_static_path(full_path):
            return JSONResponse(status_code=404, content={"detail": "Not found."})
        candidate = (STATIC_DIR / full_path).resolve()
        # Only serve real files inside the build folder; everything else is a
        # client-side route (e.g. /alerts) and gets the app shell.
        if full_path and candidate.is_file() and STATIC_DIR in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(STATIC_DIR / "index.html")
