"""Database setup: a single SQLite file, accessed through SQLAlchemy.

The database path can be overridden with the STOCKSENTRY_DB_URL environment
variable (the test-suite uses this to work on a throwaway database).
"""
import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_URL = f"sqlite:///{BACKEND_DIR / 'stocksentry.db'}"

DATABASE_URL = os.getenv("STOCKSENTRY_DB_URL", DEFAULT_DB_URL)

engine = create_engine(
    DATABASE_URL,
    # SQLite objects may only be used on the thread that created them unless
    # this flag is off; FastAPI serves requests from a thread pool.
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _record):
    """SQLite ignores foreign keys (and ON DELETE CASCADE) unless asked."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency that yields one session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables if they do not exist yet."""
    from app import models  # noqa: F401  (registers the models on Base)

    Base.metadata.create_all(bind=engine)
