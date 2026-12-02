"""Shared test fixtures: every test gets a fresh, empty SQLite database."""
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest

# Point the app at a throwaway database BEFORE it is imported.
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["STOCKSENTRY_DB_URL"] = f"sqlite:///{_tmp.name}"
os.environ["STOCKSENTRY_SEED_DEMO"] = "false"
os.environ["STOCKSENTRY_ENV"] = "test"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import rate_limiter  # noqa: E402

# Count dates relative to today, so the suite keeps working as time passes.
EARLIER = (date.today() - timedelta(days=30)).isoformat()
DEFAULT_SNAPSHOT = (date.today() - timedelta(days=7)).isoformat()
LATER = date.today().isoformat()

HEADER = (
    "product_id,product_name,category,unit_price,opening_stock,stock_received,units_sold,"
    "returns,transfers_out,adjustments,recorded_stock,shelf_count,backroom_count,period_days\n"
)


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    rate_limiter.reset()  # each test starts with a clean request count
    with TestClient(app) as c:
        yield c


def csv_bytes(*rows: str) -> bytes:
    return (HEADER + "\n".join(rows) + "\n").encode()


def upload(client, content: bytes, name: str = "test.csv", snapshot: str = DEFAULT_SNAPSHOT):
    return client.post(
        "/api/upload",
        files={"file": (name, content, "text/csv")},
        data={"snapshot_date": snapshot},
    )
