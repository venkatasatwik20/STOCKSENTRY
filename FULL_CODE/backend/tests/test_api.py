"""API tests: upload validation, alert workflow, reports, settings, demo data."""
import csv
import io

from tests.conftest import DEFAULT_SNAPSHOT, EARLIER, LATER, csv_bytes, upload

NORMAL = "P-1,Normal item,Test,50,20,10,14,0,0,0,16,10,6,7"
PHANTOM = "P-2,Phantom item,Test,60,60,100,84,0,0,0,76,0,0,7"
REPLENISH = "P-3,Backroom item,Test,40,20,10,14,0,0,0,16,0,16,7"


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_empty_state_summary(client):
    body = client.get("/api/summary").json()
    assert body["has_data"] is False
    assert client.get("/api/items").json() == []


def test_valid_upload_creates_snapshot_and_alerts(client):
    res = upload(client, csv_bytes(NORMAL, PHANTOM, REPLENISH))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["rows_imported"] == 3
    assert body["rows_rejected"] == 0
    assert body["flagged_products"] == 2
    assert body["high_priority"] == 1

    items = {i["product_id"]: i for i in client.get("/api/items").json()}
    assert items["P-1"]["alert"] is None
    assert items["P-2"]["finding"] == "phantom_stock_out"
    assert items["P-2"]["alert"]["status"] == "open"
    assert items["P-3"]["finding"] == "replenish_shelf"

    summary = client.get("/api/summary").json()
    assert summary["total_products"] == 3
    assert summary["requiring_verification"] == 2
    assert summary["value_at_risk"] == 76 * 60


# --- 6. invalid CSV ---------------------------------------------------------------
def test_wrong_file_type_rejected(client):
    res = upload(client, b"hello", name="stock.xlsx")
    assert res.status_code == 422
    assert "csv" in res.json()["detail"].lower()


def test_missing_required_column_rejected(client):
    res = upload(client, b"product_id,product_name\nA,B\n")
    assert res.status_code == 422
    assert "Missing required column" in res.json()["detail"]


def test_empty_file_rejected(client):
    assert upload(client, b"").status_code == 422


def test_headers_are_normalised(client):
    content = (
        "Product ID,Product Name,Opening Stock,Stock Received,Units Sold,Returns,Transfers Out,"
        "Recorded Stock,Shelf Count,Backroom Count\n﻿X-1,Item,10,0,4,0,0,6,3,3\n"
    ).encode("utf-8-sig")
    res = upload(client, content)
    assert res.status_code == 200, res.text
    assert res.json()["rows_imported"] == 1


# --- 7. missing data ------------------------------------------------------------
def test_rows_with_missing_or_invalid_values_are_reported_not_silently_used(client):
    res = upload(client, csv_bytes(
        NORMAL,
        "P-9,Missing count,Test,50,20,10,14,0,0,0,,10,6,7",
        "P-10,Negative,Test,50,20,10,14,0,0,0,16,-1,6,7",
        "P-11,Text,Test,50,twenty,10,14,0,0,0,16,10,6,7",
    ))
    assert res.status_code == 200
    body = res.json()
    assert body["rows_imported"] == 1
    assert body["rows_rejected"] == 3
    messages = " ".join(e["message"] for e in body["errors"])
    assert "recorded_stock is missing" in messages
    assert "cannot be negative" in messages
    assert "whole number" in messages
    assert {e["row"] for e in body["errors"]} == {3, 4, 5}


def test_all_rows_invalid_returns_error_list(client):
    res = upload(client, csv_bytes("P-9,Missing,Test,50,,10,14,0,0,0,16,10,6,7"))
    assert res.status_code == 422
    detail = res.json()["detail"]
    assert detail["errors"][0]["field"] == "opening_stock"


# --- 8. duplicate product records -------------------------------------------------
def test_duplicate_product_ids_are_all_rejected(client):
    res = upload(client, csv_bytes(NORMAL, "P-2,Dup A,Test,1,5,0,1,0,0,0,4,4,0,7", "p-2,Dup B,Test,1,5,0,1,0,0,0,4,2,2,7"))
    body = res.json()
    assert body["rows_imported"] == 1
    assert body["rows_rejected"] == 2
    assert all("Duplicate" in e["message"] for e in body["errors"])


def test_older_snapshot_date_rejected(client):
    upload(client, csv_bytes(NORMAL), snapshot=DEFAULT_SNAPSHOT)
    res = upload(client, csv_bytes(NORMAL), snapshot=EARLIER)
    assert res.status_code == 422


# --- 10. alert resolution ----------------------------------------------------------
def _phantom_alert_id(client) -> int:
    upload(client, csv_bytes(NORMAL, PHANTOM))
    item = next(i for i in client.get("/api/items").json() if i["product_id"] == "P-2")
    return item["alert"]["id"]


def test_alert_workflow_investigate_resolve_reopen(client):
    alert_id = _phantom_alert_id(client)

    res = client.patch(f"/api/alerts/{alert_id}", json={"status": "investigating", "note": "Counting aisle 4"})
    assert res.status_code == 200
    assert res.json()["alert"]["status"] == "investigating"

    res = client.patch(f"/api/alerts/{alert_id}", json={"status": "resolved", "resolution": "stock_found", "note": "Found in receiving bay"})
    assert res.status_code == 200
    alert = res.json()["alert"]
    assert alert["status"] == "resolved" and alert["resolution"] == "stock_found"

    summary = client.get("/api/summary").json()
    assert summary["requiring_verification"] == 0
    assert summary["open_high_priority"] == 0

    res = client.patch(f"/api/alerts/{alert_id}", json={"status": "open", "note": ""})
    assert res.json()["alert"]["resolution"] is None


def test_resolve_requires_outcome(client):
    alert_id = _phantom_alert_id(client)
    res = client.patch(f"/api/alerts/{alert_id}", json={"status": "resolved"})
    assert res.status_code == 422


def test_confirmed_loss_requires_note(client):
    alert_id = _phantom_alert_id(client)
    res = client.patch(f"/api/alerts/{alert_id}", json={"status": "resolved", "resolution": "confirmed_loss"})
    assert res.status_code == 422


def test_invalid_status_is_rejected_with_readable_message(client):
    alert_id = _phantom_alert_id(client)
    res = client.patch(f"/api/alerts/{alert_id}", json={"status": "deleted"})
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], str)


def test_unknown_alert_returns_404(client):
    assert client.patch("/api/alerts/9999", json={"status": "investigating"}).status_code == 404


def test_old_snapshot_alerts_are_locked(client):
    alert_id = _phantom_alert_id(client)
    upload(client, csv_bytes(NORMAL), snapshot=LATER)
    assert client.patch(f"/api/alerts/{alert_id}", json={"status": "investigating"}).status_code == 409


# --- reports ------------------------------------------------------------------------
def test_discrepancy_export_contains_reason_and_action(client):
    upload(client, csv_bytes(NORMAL, PHANTOM, REPLENISH))
    res = client.get("/api/reports/discrepancies.csv")
    assert res.status_code == 200
    rows = list(csv.DictReader(io.StringIO(res.text)))
    assert {r["product_id"] for r in rows} == {"P-2", "P-3"}
    phantom = next(r for r in rows if r["product_id"] == "P-2")
    assert phantom["priority"] == "High"
    assert phantom["reason_for_alert"]
    assert phantom["recommended_action"]

    high_only = list(csv.DictReader(io.StringIO(client.get("/api/reports/discrepancies.csv?priority=High").text)))
    assert [r["product_id"] for r in high_only] == ["P-2"]

    everything = list(csv.DictReader(io.StringIO(client.get("/api/reports/discrepancies.csv?include_all=true").text)))
    assert len(everything) == 3


def test_export_without_data_is_409(client):
    assert client.get("/api/reports/discrepancies.csv").status_code == 409


# --- settings -----------------------------------------------------------------------
def test_settings_update_rescores_current_snapshot(client):
    upload(client, csv_bytes(NORMAL, PHANTOM, REPLENISH))
    before = {i["product_id"]: i["priority"] for i in client.get("/api/items").json()}
    assert before["P-3"] == "Low"  # slow-selling replenishment scores 38
    res = client.put("/api/settings", json={"tolerance_units": 0, "high_threshold": 90, "medium_threshold": 30, "currency": "INR"})
    assert res.status_code == 200
    for item in client.get("/api/items").json():
        s = item["score"]
        expected = "None" if s == 0 else "High" if s >= 90 else "Medium" if s >= 30 else "Low"
        assert item["priority"] == expected
    after = {i["product_id"]: i["priority"] for i in client.get("/api/items").json()}
    assert after["P-3"] == "Medium"


def test_settings_reject_inverted_thresholds(client):
    res = client.put("/api/settings", json={"tolerance_units": 0, "high_threshold": 40, "medium_threshold": 60, "currency": "INR"})
    assert res.status_code == 422


# --- demo data ----------------------------------------------------------------------
def test_demo_reset_loads_labelled_synthetic_scenarios(client):
    assert client.post("/api/demo/reset").status_code == 200
    runs = client.get("/api/runs").json()
    assert len(runs) == 4
    items = {i["product_id"]: i for i in client.get("/api/items").json()}
    assert all(pid.startswith("SYN-") for pid in items)
    expected = {
        "SYN-1010": "healthy",            # TS-01
        "SYN-1013": "phantom_stock_out",  # TS-02
        "SYN-1009": "replenish_shelf",    # TS-03
        "SYN-1028": "record_error",       # TS-04
        "SYN-1021": "unaccounted_stock",  # TS-05
        "SYN-1025": "true_stock_out",     # TS-06
        "SYN-1017": "low_shelf",          # TS-07
        "SYN-1035": "ledger_anomaly",     # TS-08
        "SYN-1042": "phantom_stock_out",  # TS-09
        "SYN-1001": "phantom_stock_out",  # TS-10
    }
    for pid, finding in expected.items():
        assert items[pid]["finding"] == finding, pid
    assert items["SYN-1001"]["priority"] == "High"

    assert client.post("/api/demo/clear").status_code == 200
    assert client.get("/api/summary").json()["has_data"] is False


def test_sample_csv_downloads(client):
    res = client.get("/api/sample-csv")
    assert res.status_code == 200
    assert res.text.startswith("product_id,product_name")


# --- stateless demo analysis -----------------------------------------------------------
COFFEE = {
    "product_name": "Coffee 200g", "unit_price": 210, "opening_stock": 40, "stock_received": 60,
    "units_sold": 35, "returns": 0, "transfers_out": 0, "adjustments": 0,
    "recorded_stock": 65, "shelf_count": 0, "backroom_count": 42,
}


def test_analyse_coffee_scenario_finds_backroom_and_remaining_gap(client):
    res = client.post("/api/analyse", json=COFFEE)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["expected_stock"] == 65
    assert "SHELF_EMPTY_RECORD_POSITIVE" in body["flags"]
    assert "BACKROOM_AVAILABLE" in body["flags"]
    assert body["unaccounted_units"] == 23
    assert body["finding"] == "unaccounted_stock"
    assert body["recommended_action"].startswith("Move 42 units from backroom to shelf now.")


def test_analyse_does_not_store_anything(client):
    client.post("/api/analyse", json=COFFEE)
    assert client.get("/api/summary").json()["has_data"] is False


def test_analyse_rejects_negative_counts(client):
    res = client.post("/api/analyse", json={**COFFEE, "shelf_count": -1})
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], str)


def test_future_count_date_is_rejected(client):
    from datetime import date, timedelta

    res = upload(client, csv_bytes(NORMAL), snapshot=(date.today() + timedelta(days=30)).isoformat())
    assert res.status_code == 422
    assert "future" in res.json()["detail"]
