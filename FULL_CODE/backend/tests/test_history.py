"""History across snapshots: per-product history, recurring and newly flagged products, KPI baselines."""
from datetime import date, timedelta

from tests.conftest import csv_bytes, upload

HEALTHY = "P-1,Milk,Dairy,50,20,10,14,0,0,0,16,10,6,7"   # count matches record and expected
PHANTOM = "P-1,Milk,Dairy,60,60,100,84,0,0,0,76,0,0,7"   # record 76, nothing counted
STEADY = "P-2,Rice,Grocery,50,20,10,14,0,0,0,16,10,6,7"


def day(offset: int) -> str:
    return (date.today() - timedelta(days=offset)).isoformat()


def load(client, *snapshots: tuple[str, ...]):
    """Upload one snapshot per tuple of rows, a week apart, oldest first."""
    n = len(snapshots)
    for i, rows in enumerate(snapshots):
        assert upload(client, csv_bytes(*rows), snapshot=day(7 * (n - 1 - i))).status_code == 200


def item(client, product_id: str) -> dict:
    return next(i for i in client.get("/api/items").json() if i["product_id"] == product_id)


def test_first_snapshot_marks_nothing_new_or_recurring(client):
    load(client, (PHANTOM, STEADY))
    milk = item(client, "P-1")
    assert milk["score"] > 0
    assert milk["new_this_snapshot"] is False and milk["recurring"] is False
    assert milk["recent_flags"] == 1 and milk["recent_window"] == 1


def test_newly_flagged_product_is_marked_new(client):
    load(client, (HEALTHY, STEADY), (PHANTOM, STEADY))
    milk = item(client, "P-1")
    assert milk["new_this_snapshot"] is True and milk["recurring"] is False
    assert item(client, "P-2")["new_this_snapshot"] is False


def test_product_flagged_three_of_four_snapshots_is_recurring(client):
    load(client, (PHANTOM, STEADY), (HEALTHY, STEADY), (PHANTOM, STEADY), (PHANTOM, STEADY))
    milk = item(client, "P-1")
    assert milk["recurring"] is True and milk["recent_flags"] == 3 and milk["recent_window"] == 4
    assert milk["new_this_snapshot"] is False  # it was already flagged last week
    summary = client.get("/api/summary").json()
    assert summary["recurring_products"] == 1


def test_window_only_counts_the_last_four_snapshots(client):
    load(client, (PHANTOM,), (PHANTOM,), (HEALTHY,), (HEALTHY,), (PHANTOM,))
    milk = item(client, "P-1")
    assert milk["recent_window"] == 4 and milk["recent_flags"] == 2 and milk["recurring"] is False


def test_history_is_oldest_first_and_stops_at_the_items_own_snapshot(client):
    load(client, (HEALTHY,), (PHANTOM,))
    milk = item(client, "P-1")
    history = client.get(f"/api/items/{milk['id']}/history").json()
    assert [h["physical_stock"] for h in history] == [16, 0]
    assert history[0]["snapshot_date"] < history[1]["snapshot_date"]
    assert history[1]["finding"] == "phantom_stock_out"


def test_history_of_an_older_record_ignores_later_snapshots(client):
    assert upload(client, csv_bytes(HEALTHY), snapshot=day(7)).status_code == 200
    older_id = item(client, "P-1")["id"]
    assert upload(client, csv_bytes(PHANTOM), snapshot=day(0)).status_code == 200
    history = client.get(f"/api/items/{older_id}/history").json()
    assert len(history) == 1 and history[0]["physical_stock"] == 16


def test_history_of_unknown_item_is_404(client):
    assert client.get("/api/items/999/history").status_code == 404


def test_history_is_capped_at_eight_snapshots(client):
    load(client, *[(HEALTHY,)] * 10)
    milk = item(client, "P-1")
    assert len(client.get(f"/api/items/{milk['id']}/history").json()) == 8


def test_summary_reports_the_previous_snapshot_for_deltas(client):
    load(client, (HEALTHY, STEADY), (PHANTOM, STEADY))
    summary = client.get("/api/summary").json()
    assert summary["previous_run"]["flagged_products"] == 0
    assert summary["run"]["flagged_products"] == 1
    assert summary["new_this_snapshot"] == 1


def test_summary_without_history_has_no_previous_run(client):
    load(client, (PHANTOM,))
    assert client.get("/api/summary").json()["previous_run"] is None


def test_alert_update_and_single_item_keep_recurrence_fields(client):
    load(client, (HEALTHY,), (PHANTOM,))
    milk = item(client, "P-1")
    single = client.get(f"/api/items/{milk['id']}").json()
    assert single["new_this_snapshot"] is True
    patched = client.patch(f"/api/alerts/{milk['alert']['id']}", json={"status": "investigating"}).json()
    assert patched["new_this_snapshot"] is True


def test_empty_database_summary(client):
    summary = client.get("/api/summary").json()
    assert summary["has_data"] is False and summary["previous_run"] is None
