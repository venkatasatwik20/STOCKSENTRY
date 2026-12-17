"""The Alembic migrations build exactly the schema the models describe, and an existing
database made before migrations existed is upgraded in place without losing rows."""
import os
import tempfile

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.database import BASELINE, Base, init_db


@pytest.fixture()
def blank_engine():
    url = os.environ.get("STOCKSENTRY_TEST_MIGRATION_URL")      # e.g. an empty PostgreSQL database in CI
    path = None
    if not url:
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        url = f"sqlite:///{path}"
    eng = create_engine(url)
    with eng.begin() as c:                                       # start from nothing
        Base.metadata.drop_all(bind=c)
        c.execute(text("DROP TABLE IF EXISTS alembic_version"))
    yield eng
    eng.dispose()
    if path:
        os.unlink(path)


def _diff(eng):
    with eng.connect() as c:
        return compare_metadata(MigrationContext.configure(c, opts={"compare_type": True}), Base.metadata)


def _version(eng):
    with eng.connect() as c:
        return c.execute(text("SELECT version_num FROM alembic_version")).scalar()


def test_migrations_match_the_models(blank_engine):
    init_db(blank_engine)
    assert _diff(blank_engine) == []
    assert set(Base.metadata.tables) <= set(inspect(blank_engine).get_table_names())


def test_running_twice_changes_nothing(blank_engine):
    init_db(blank_engine)
    v = _version(blank_engine)
    init_db(blank_engine)
    assert _version(blank_engine) == v and _diff(blank_engine) == []


def test_database_from_before_migrations_is_adopted_without_data_loss(blank_engine):
    # the r1-merge schema: everything made by create_all, without the newer users column
    Base.metadata.create_all(bind=blank_engine)
    with blank_engine.begin() as c:
        c.execute(text("ALTER TABLE users DROP COLUMN tokens_valid_after"))
        c.execute(text("INSERT INTO settings (key, value) VALUES ('keep', 'me')"))
        c.execute(text("INSERT INTO users (email, full_name, password_hash, role, is_active, created_at) "
                       "VALUES ('a@b.cd', '', 'x', 'admin', true, CURRENT_TIMESTAMP)"))
    init_db(blank_engine)
    assert _version(blank_engine) is not None and _diff(blank_engine) == []
    with blank_engine.connect() as c:
        assert c.execute(text("SELECT value FROM settings WHERE key = 'keep'")).scalar() == "me"
        assert c.execute(text("SELECT email FROM users")).scalar() == "a@b.cd"


def test_baseline_name_is_stable():
    assert BASELINE == "0001_baseline"     # renaming it would make deployed databases re-run it
