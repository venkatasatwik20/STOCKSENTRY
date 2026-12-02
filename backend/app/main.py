"""STOCKSENTRY API entry point.

Run from the backend folder:  uvicorn app.main:app --reload --port 8000
"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.database import SessionLocal, init_db
from app.models import AnalysisRun
from app.routes import alerts, dashboard, inventory, reports
from app.services.demo import load_demo

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("stocksentry")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # First start: load the synthetic demo so nobody meets an empty dashboard.
    # Set STOCKSENTRY_SEED_DEMO=false to start empty instead.
    if os.getenv("STOCKSENTRY_SEED_DEMO", "true").lower() == "true":
        with SessionLocal() as db:
            if db.query(AnalysisRun).first() is None:
                load_demo(db)
                log.info("Loaded synthetic demo data")
    yield


app = FastAPI(title="STOCKSENTRY API", version="1.0.0", lifespan=lifespan)

origins = os.getenv("STOCKSENTRY_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origins if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


MAX_UPLOAD_REQUEST_BYTES = 2 * 1024 * 1024 + 256 * 1024  # the 2 MB file plus form overhead


@app.middleware("http")
async def limit_upload_size(request: Request, call_next):
    """Refuse oversized uploads from the declared size, before the body is read."""
    if request.url.path == "/api/upload":
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > MAX_UPLOAD_REQUEST_BYTES:
            return JSONResponse(status_code=413, content={"detail": "The file is larger than 2 MB. Split it into smaller snapshots."})
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, exc: RequestValidationError):
    """Turn Pydantic's technical errors into one readable sentence."""
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(p) for p in first.get("loc", [])[1:]) or "request"
    return JSONResponse(status_code=422, content={"detail": f"Invalid value for {field}: {first.get('msg', 'check the input')}."})


@app.exception_handler(Exception)
async def unexpected_handler(_request: Request, exc: Exception):
    log.exception("Unhandled error", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. Try again."})


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.include_router(inventory.router)
app.include_router(alerts.router)
app.include_router(dashboard.router)
app.include_router(reports.router)


# ---------------------------------------------------------------------------
# Production: serve the built React app from the same server, so the whole
# product is one service with one URL. During development Vite serves the
# frontend instead and this block does nothing (the dist folder is absent).
# ---------------------------------------------------------------------------
STATIC_DIR = Path(
    os.getenv("STOCKSENTRY_STATIC_DIR", Path(__file__).resolve().parent.parent.parent / "frontend" / "dist")
).resolve()

if (STATIC_DIR / "index.html").exists():
    log.info("Serving frontend from %s", STATIC_DIR)

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            return JSONResponse(status_code=404, content={"detail": "Not found."})
        candidate = (STATIC_DIR / full_path).resolve()
        # Only serve real files inside the build folder; everything else is a
        # client-side route (e.g. /alerts) and gets the app shell.
        if full_path and candidate.is_file() and STATIC_DIR in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(STATIC_DIR / "index.html")
