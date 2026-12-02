"""Unit tests for reconciliation, classification and scoring (no database)."""
from app.detection import DetectionSettings, analyse, priority_for
from app.reconciliation import InventoryInput, expected_stock, reconcile


def make(**overrides) -> InventoryInput:
    base = dict(
        product_id="T-1", product_name="Test item", opening_stock=20, stock_received=10,
        units_sold=14, returns=0, transfers_out=0, adjustments=0,
        recorded_stock=16, shelf_count=10, backroom_count=6, unit_price=100.0, period_days=7,
    )
    base.update(overrides)
    return InventoryInput(**base)


# --- reconciliation ---------------------------------------------------------
def test_expected_stock_formula():
    row = make(opening_stock=50, stock_received=24, returns=2, units_sold=30, transfers_out=4, adjustments=1)
    assert expected_stock(row) == 50 + 24 + 2 - 30 - 4 - 1


def test_reconcile_gaps_and_velocity():
    rec = reconcile(make(recorded_stock=20, shelf_count=5, backroom_count=3))
    assert rec.expected_stock == 16
    assert rec.record_gap == 4
    assert rec.physical_stock == 8
    assert rec.physical_gap == 12
    assert rec.sales_velocity == 2.0


# --- 1. normal availability ---------------------------------------------------
def test_normal_stock_is_healthy_with_zero_score():
    a = analyse(make())
    assert a.finding == "healthy"
    assert a.score == 0
    assert a.priority == "None"
    assert not a.needs_alert


# --- 2. empty shelf with positive system inventory -----------------------------
def test_empty_shelf_and_backroom_with_positive_record_is_suspected_phantom():
    a = analyse(make(shelf_count=0, backroom_count=0))
    assert a.finding == "phantom_stock_out"
    assert "SHELF_EMPTY_RECORD_POSITIVE" in a.flags and "NOTHING_FOUND" in a.flags
    assert a.unaccounted_units == 16
    assert a.value_at_risk == 1600.0
    assert "Suspected" in a.finding_label  # never presented as confirmed


# --- 3. backroom stock available but shelf empty -------------------------------
def test_empty_shelf_with_backroom_stock_is_replenishment_not_phantom():
    a = analyse(make(shelf_count=0, backroom_count=16))
    assert a.finding == "replenish_shelf"
    assert "BACKROOM_AVAILABLE" in a.flags
    assert "NOTHING_FOUND" not in a.flags
    assert a.unaccounted_units == 0
    assert a.value_at_risk == 0


# --- 4. inventory mismatch -----------------------------------------------------
def test_count_matching_ledger_but_not_record_is_record_error():
    a = analyse(make(recorded_stock=22))  # ledger 16, count 16, record 22
    assert a.finding == "record_error"
    assert "RECORD_MISMATCH" in a.flags
    assert "from 22 to 16" in a.recommended_action


def test_count_below_record_and_ledger_is_unaccounted_stock():
    a = analyse(make(shelf_count=5, backroom_count=2))  # 7 counted, 16 expected and recorded
    assert a.finding == "unaccounted_stock"
    assert a.unaccounted_units == 9


def test_negative_expected_stock_is_ledger_anomaly():
    a = analyse(make(opening_stock=2, stock_received=0, units_sold=10, recorded_stock=6, shelf_count=4, backroom_count=2))
    assert a.reconciliation.expected_stock == -8
    assert a.finding == "ledger_anomaly"
    assert "NEGATIVE_EXPECTED" in a.flags


# --- 5. zero inventory -----------------------------------------------------------
def test_everything_zero_is_genuine_stock_out_without_alert():
    a = analyse(make(opening_stock=5, stock_received=0, units_sold=5, recorded_stock=0, shelf_count=0, backroom_count=0))
    assert a.finding == "true_stock_out"
    assert a.score == 0
    assert not a.needs_alert
    assert "reorder" in a.recommended_action.lower()


# --- 9. high-priority alert generation -------------------------------------------
def test_fast_selling_phantom_scores_high():
    a = analyse(make(opening_stock=60, stock_received=100, units_sold=84, recorded_stock=76,
                     shelf_count=0, backroom_count=0, unit_price=60))
    assert a.priority == "High"
    assert a.score >= 70
    assert sum(f.points for f in a.breakdown) >= a.score  # score is the (capped) sum of its factors


def test_phantom_outranks_replenishment_for_same_product():
    phantom = analyse(make(shelf_count=0, backroom_count=0))
    replenish = analyse(make(shelf_count=0, backroom_count=16))
    assert phantom.score > replenish.score


def test_score_breakdown_is_explained_and_bounded():
    a = analyse(make(shelf_count=0, backroom_count=0))
    assert len(a.breakdown) == 5
    for f in a.breakdown:
        assert 0 <= f.points <= f.max_points
        assert f.detail
    assert 0 <= a.score <= 100
    assert len(a.reasons) >= 3


def test_tolerance_suppresses_small_differences():
    row = make(shelf_count=9, backroom_count=6)  # 1 unit short
    assert analyse(row, DetectionSettings(tolerance_units=0)).finding == "unaccounted_stock"
    assert analyse(row, DetectionSettings(tolerance_units=1)).finding == "healthy"


def test_priority_thresholds():
    s = DetectionSettings(high_threshold=70, medium_threshold=40)
    assert priority_for(0, s) == "None"
    assert priority_for(39, s) == "Low"
    assert priority_for(40, s) == "Medium"
    assert priority_for(70, s) == "High"
