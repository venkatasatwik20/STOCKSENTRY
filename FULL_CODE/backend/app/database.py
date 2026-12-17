"""Database setup: a single SQLite file, accessed through SQLAlchemy.

The database path can be overridden with the STOCKSENTRY_DB_URL environment
variable (the test-suite uses this to work on a throwaway database).
"""
import os
import stat
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

DATABASE_URL = settings.db_url

IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    # SQLite objects may only be used on the thread that created them unless
    # this flag is off; FastAPI serves requests from a thread pool.
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    pool_pre_ping=not IS_SQLITE,
)

if IS_SQLITE:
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
    """Create missing tables, and add indexes introduced after a database was created.

    Non-destructive: existing rows are never changed or removed.
    """
    import logging

    from sqlalchemy import text

    from app import models, models_r1  # noqa: F401  (registers the models on Base)

    Base.metadata.create_all(bind=engine)
    _restrict_file_permissions()
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_items_run_product ON inventory_items (run_id, product_id)"))
    except Exception:  # an older database that already holds duplicates: keep working, just warn
        logging.getLogger("stocksentry").warning("Could not add the one-row-per-product index; existing data has duplicates.")


def _restrict_file_permissions() -> None:
    """Make the SQLite file readable and writable by the server's own user only.

    No effect on Windows, whose permissions work differently.
    """
    if not IS_SQLITE:
        return
    path = DATABASE_URL.removeprefix("sqlite:///")
    if os.name != "posix" or path in ("", ":memory:"):
        return
    for candidate in (Path(path), Path(path + "-journal"), Path(path + "-wal")):
        try:
            if candidate.exists():
                candidate.chmod(stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass  # e.g. a read-only mount: keep running
