"""STOCKSENTRY API entry point.

Run from the backend folder:  uvicorn app.main:app --reload --port 8000
"""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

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
