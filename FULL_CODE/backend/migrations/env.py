"""Alembic environment: uses the app's own engine and models, so there is one source of truth."""
from alembic import context

from app import models, models_r1  # noqa: F401  (registers every table on Base.metadata)
from app.database import Base, engine

target_metadata = Base.metadata


def run_migrations_online() -> None:
    connection = context.config.attributes.get("connection")
    if connection is not None:          # called from init_db with an open connection
        _run(connection)
        return
    with engine.begin() as conn:
        _run(conn)


def _run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata,
                      render_as_batch=connection.dialect.name == "sqlite", compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline (SQL script) mode is not used by this project.")
run_migrations_online()
