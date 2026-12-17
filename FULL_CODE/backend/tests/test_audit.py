"""Regression tests written during the December 2026 audit.

Each test pins down a specific defect or edge case: what the importer accepts,
what it rejects, that failures never change stored data, that exports are safe
to open in a spreadsheet, and that changes persist across a restart.
"""
import csv
import io

import pytest
from sqlalchemy import select

from app.database import SessionLocal, engine
from app.detection import analyse
from app.models import Alert
from app.reconciliation import InventoryInput
from tests.conftest import HEADER, LATER, csv_bytes, upload

NORMAL = "P-1,Normal item,Test,50,20,10,14,0,0,0,16,10,6,7"
PHANTOM = "P-2,Phantom item,Test,60,60,100,84,0,0,0,76,0,0,7"


# --------------------------------------------------------------------------
# Reconciliation checked against independently worked examples
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "opening,received,returns,sold,transfers,adjust,expected",
    [
        (100, 50, 5, 80, 10, 3, 62),   # every term in play
        (0, 0, 0, 0, 0, 0, 0),         # empty item
        (10, 0, 0, 25, 0, 0, -15),     # sold more than was available
        (20, 0, 0, 5, 0, -4, 19),      # negative adjustment = stock found
        (1_000_000, 0, 0, 1, 0, 0, 999_999),
    ],
)
def test_expected_stock_matches_hand_calculation(opening, received, returns, sold, transfers, adjust, expected):
    row = InventoryInput(
        product_id="X", product_name="X", opening_stock=opening, stock_received=received, returns=returns,
        units_sold=sold, transfers_out=transfers, adjustments=adjust, recorded_stock=0, shelf_count=0, backroom_count=0,
    )
    assert analyse(row).reconciliation.expected_stock == expected


def test_unexpected_sales_value_is_flagged_not_crashing():
    """Sales larger than all stock ever available: a ledger problem, never a crash."""
    row = InventoryInput(
        product_id="X", product_name="X", opening_stock=5, stock_received=0, returns=0, units_sold=500,
        transfers_out=0, recorded_stock=10, shelf_count=6, backroom_count=4,
    )
    result = analyse(row)
    assert result.reconciliation.expected_stock == -495
    assert "NEGATIVE_EXPECTED" in result.flags
    assert result.finding == "ledger_anomaly"


# --------------------------------------------------------------------------
# CSV import edge cases
# --------------------------------------------------------------------------
def test_counts_too_large_for_the_database_are_rejected_not_500(client):
    """1e20 used to pass validation and then fail inside SQLite with a 500."""
    res = upload(client, csv_bytes("BIG,Big,Test,50,100000000000000000000,0,0,0,0,0,1,1,0,7", NORMAL))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["rows_imported"] == 1
    assert any("too large" in e["message"] for e in body["errors"])


def test_semicolon_delimited_file_is_accepted(client):
    """Excel in many locales saves CSV with semicolons."""
    content = (HEADER.replace(",", ";") + NORMAL.replace(",", ";") + "\n").encode()
    res = upload(client, content)
    assert res.status_code == 200, res.text
    assert res.json()["rows_imported"] == 1


def test_utf16_file_is_decoded(client):
    """Excel's 'Unicode Text' export is UTF-16 with a byte-order mark."""
    content = (HEADER + NORMAL + "\n").encode("utf-16")
    res = upload(client, content)
    assert res.status_code == 200, res.text
    assert res.json()["rows_imported"] == 1


def test_extra_columns_are_ignored(client):
    content = (HEADER.strip() + ",supplier,notes\n" + NORMAL + ",Acme,hello\n").encode()
    res = upload(client, content)
    assert res.status_code == 200
    assert res.json()["rows_imported"] == 1


def test_malformed_row_with_too_many_fields_gives_readable_error(client):
    res = upload(client, csv_bytes(NORMAL, NORMAL.replace("P-1", "P-9") + ",1,2,3,4,5"))
    assert res.status_code == 422
    assert "could not be read" in res.json()["detail"].lower()


def test_header_only_file_is_rejected_with_message(client):
    res = upload(client, HEADER.encode())
    assert res.status_code == 422
    detail = res.json()["detail"]
    assert "no valid rows" in (detail["message"] if isinstance(detail, dict) else detail).lower()


def test_oversized_upload_is_rejected_before_parsing(client):
    big = HEADER.encode() + (NORMAL + "\n").encode() * 60_000  # about 3 MB
    res = upload(client, big)
    assert res.status_code == 413
    assert "2 MB" in res.json()["detail"]


# --------------------------------------------------------------------------
# Failed uploads never change stored data
# --------------------------------------------------------------------------
def test_rejected_upload_leaves_existing_snapshot_untouched(client):
    upload(client, csv_bytes(NORMAL, PHANTOM))
    before = client.get("/api/summary").json()
    assert upload(client, b"product_id\nX\n", snapshot=LATER).status_code == 422
    assert upload(client, csv_bytes("P-9,Bad,Test,50,,1,1,0,0,0,1,1,0,7"), snapshot=LATER).status_code == 422
    after = client.get("/api/summary").json()
    assert after == before


def test_database_failure_during_import_rolls_back(client, monkeypatch):
    upload(client, csv_bytes(NORMAL))
    before = client.get("/api/runs").json()

    import app.services.analysis as analysis

    real_apply = analysis._apply_analysis
    calls = {"n": 0}

    def flaky(item, settings):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("simulated failure half-way through an import")
        return real_apply(item, settings)

    monkeypatch.setattr(analysis, "_apply_analysis", flaky)
    res = upload(client, csv_bytes(NORMAL, PHANTOM.replace("P-2", "P-3")), snapshot=LATER)
    assert res.status_code == 500
    assert "Traceback" not in res.text and "RuntimeError" not in res.text
    assert client.get("/api/runs").json() == before


# --------------------------------------------------------------------------
# Persistence across a restart
# --------------------------------------------------------------------------
def test_alert_status_persists_after_engine_restart(client):
    upload(client, csv_bytes(NORMAL, PHANTOM))
    item = next(i for i in client.get("/api/items").json() if i["product_id"] == "P-2")
    client.patch(f"/api/alerts/{item['alert']['id']}", json={"status": "investigating", "note": "aisle 4"})

    engine.dispose()  # drop every pooled connection, as a process restart would
    with SessionLocal() as db:
        alert = db.scalars(select(Alert).where(Alert.id == item["alert"]["id"])).one()
        assert alert.status == "investigating"
        assert alert.note == "aisle 4"


# --------------------------------------------------------------------------
# Exports are safe to open in Excel
# --------------------------------------------------------------------------
def test_export_neutralises_spreadsheet_formulas(client):
    evil = "P-7,=HYPERLINK(\"http://example.invalid\"),Test,50,60,100,84,0,0,0,76,0,0,7"
    upload(client, csv_bytes(evil))
    text = client.get("/api/reports/discrepancies.csv").text
    row = next(csv.DictReader(io.StringIO(text)))
    assert row["product_name"].startswith("'=")


# --------------------------------------------------------------------------
# Demo controls can be switched off for a public deployment
# --------------------------------------------------------------------------
def test_demo_controls_can_be_disabled(client, monkeypatch):
    monkeypatch.setenv("STOCKSENTRY_DEMO_CONTROLS", "false")
    assert client.post("/api/demo/clear").status_code == 403
    assert client.post("/api/demo/reset").status_code == 403


# --------------------------------------------------------------------------
# Static file serving cannot escape the build folder
# --------------------------------------------------------------------------
def test_static_route_does_not_serve_files_outside_the_build(client):
    for path in ("/%2e%2e/backend/app/main.py", "/..%2F..%2Fbackend%2Fapp%2Fmain.py", "/../../etc/passwd"):
        res = client.get(path)
        assert "import" not in res.text and "root:" not in res.text, path


def test_database_refuses_duplicate_product_in_one_snapshot(client):
    """Belt and braces: even if the importer missed a duplicate, SQLite rejects it."""
    from sqlalchemy.exc import IntegrityError

    from app.models import InventoryItem

    upload(client, csv_bytes(NORMAL))
    with SessionLocal() as db:
        original = db.scalars(select(InventoryItem)).first()
        clone = InventoryItem(**{c.name: getattr(original, c.name) for c in InventoryItem.__table__.columns if c.name != "id"})
        db.add(clone)
        with pytest.raises(IntegrityError):
            db.commit()


@pytest.mark.parametrize("price", ["nan", "inf", "-1", "99999999999"])
def test_unreadable_or_out_of_range_prices_are_rejected(client, price):
    """'nan' used to pass the non-negative check and then break JSON responses."""
    res = upload(client, csv_bytes(f"P-5,Odd price,Test,{price},20,10,14,0,0,0,16,10,6,7", NORMAL))
    assert res.status_code == 200, res.text
    errors = res.json()["errors"]
    assert errors and errors[0]["field"] == "unit_price"
    assert client.get("/api/summary").status_code == 200
