"""Database setup: SQLite by default, PostgreSQL when STOCKSENTRY_DB_URL points at one.

The schema is managed by Alembic migrations (migrations/versions), applied by init_db()
at start-up. The test-suite points STOCKSENTRY_DB_URL at a throwaway database.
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


MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"
BASELINE = "0001_baseline"


def _alembic_config(connection):
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.attributes["connection"] = connection
    return cfg


def init_db(bind=None) -> None:
    """Bring the database schema up to date with the migrations in migrations/versions.

    * New database: every migration runs (creates all tables).
    * Database made before migrations existed (tables made by create_all): missing tables
      and columns of the baseline are added, then it is marked as at the baseline, and
      later migrations run. Nothing is ever dropped or rewritten.
    Concurrent starts on PostgreSQL are serialised with an advisory lock.
    """
    import logging

    from alembic import command
    from sqlalchemy import inspect, text

    from app import models, models_r1  # noqa: F401  (registers the models on Base)

    log = logging.getLogger("stocksentry")
    bind = bind or engine
    sqlite = bind.dialect.name == "sqlite"
    with bind.begin() as conn:
        if not sqlite:
            conn.execute(text("SELECT pg_advisory_xact_lock(7466734)"))
        tables = set(inspect(conn).get_table_names())
        cfg = _alembic_config(conn)
        if "alembic_version" not in tables and tables & set(Base.metadata.tables):
            log.info("Database predates migrations: adding anything missing, then marking it at the baseline")
            Base.metadata.create_all(bind=conn)
            cols = {c["name"] for c in inspect(conn).get_columns("users")}
            if "tokens_valid_after" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN tokens_valid_after "
                                  + ("DATETIME" if sqlite else "TIMESTAMP WITH TIME ZONE")))
            idx = {i["name"] for i in inspect(conn).get_indexes("inventory_items")}
            if "ux_items_run_product" not in idx:
                try:
                    with conn.begin_nested():
                        conn.execute(text("CREATE UNIQUE INDEX ux_items_run_product ON inventory_items (run_id, product_id)"))
                except Exception:  # existing duplicates: keep working, just warn
                    log.warning("Could not add the one-row-per-product index; existing data has duplicates.")
            command.stamp(cfg, BASELINE)
        command.upgrade(cfg, "head")
    if bind is engine:
        _restrict_file_permissions()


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
