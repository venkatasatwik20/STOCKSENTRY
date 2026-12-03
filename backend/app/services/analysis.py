"""Glue between the detection engine and the database.

Everything the API returns about inventory is computed here from stored rows,
so the dashboard, alerts and exports never disagree with each other.
"""
import json
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.detection import FINDING_LABELS, FLAG_LABELS, DetectionSettings, analyse
from app.models import Alert, AnalysisRun, InventoryItem, Setting
from app.reconciliation import InventoryInput

DEFAULT_SETTINGS = {
    "tolerance_units": "0",
    "high_threshold": "70",
    "medium_threshold": "40",
    "currency": "INR",
}

FINDING_ORDER = [
    "phantom_stock_out",
    "unaccounted_stock",
    "record_error",
    "ledger_anomaly",
    "replenish_shelf",
    "low_shelf",
    "true_stock_out",
    "healthy",
]
PRIORITY_ORDER = ["High", "Medium", "Low"]
STATUS_LABELS = {"open": "Open", "investigating": "Under investigation", "resolved": "Resolved"}


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def get_settings_dict(db: Session) -> dict[str, str]:
    stored = {s.key: s.value for s in db.scalars(select(Setting))}
    return {**DEFAULT_SETTINGS, **stored}


def get_detection_settings(db: Session) -> DetectionSettings:
    s = get_settings_dict(db)
    return DetectionSettings(
        tolerance_units=int(s["tolerance_units"]),
        high_threshold=int(s["high_threshold"]),
        medium_threshold=int(s["medium_threshold"]),
    )


def save_settings(db: Session, values: dict[str, str]) -> None:
    for key, value in values.items():
        existing = db.get(Setting, key)
        if existing:
            existing.value = str(value)
        else:
            db.add(Setting(key=key, value=str(value)))
    db.commit()


# ---------------------------------------------------------------------------
# Runs and items
# ---------------------------------------------------------------------------
def current_run(db: Session) -> AnalysisRun | None:
    return db.scalars(
        select(AnalysisRun).order_by(AnalysisRun.snapshot_date.desc(), AnalysisRun.id.desc()).limit(1)
    ).first()


def _item_input(item: InventoryItem) -> InventoryInput:
    return InventoryInput(
        product_id=item.product_id,
        product_name=item.product_name,
        category=item.category,
        unit_price=item.unit_price,
        opening_stock=item.opening_stock,
        stock_received=item.stock_received,
        units_sold=item.units_sold,
        returns=item.returns,
        transfers_out=item.transfers_out,
        adjustments=item.adjustments,
        recorded_stock=item.recorded_stock,
        shelf_count=item.shelf_count,
        backroom_count=item.backroom_count,
        period_days=item.period_days,
        scenario=item.scenario,
    )


def _apply_analysis(item: InventoryItem, settings: DetectionSettings) -> bool:
    """Run the engine on one item and store the results. Returns needs_alert."""
    result = analyse(_item_input(item), settings)
    rec = result.reconciliation
    item.expected_stock = rec.expected_stock
    item.record_gap = rec.record_gap
    item.physical_stock = rec.physical_stock
    item.sales_velocity = rec.sales_velocity
    item.unaccounted_units = result.unaccounted_units
    item.value_at_risk = result.value_at_risk
    item.finding = result.finding
    item.flags = json.dumps(result.flags)
    item.score = result.score
    item.priority = result.priority
    item.score_breakdown = json.dumps(
        [
            {"factor": f.factor, "points": f.points, "max_points": f.max_points, "detail": f.detail}
            for f in result.breakdown
        ]
    )
    item.reasons = json.dumps(result.reasons)
    item.recommended_action = result.recommended_action
    return result.needs_alert


def create_run(
    db: Session,
    rows: list[InventoryInput],
    filename: str,
    snapshot_date: date,
    rows_received: int,
    rows_rejected: int,
    commit: bool = True,
) -> AnalysisRun:
    settings = get_detection_settings(db)
    run = AnalysisRun(
        snapshot_date=snapshot_date,
        source_filename=filename[:255],
        rows_received=rows_received,
        rows_rejected=rows_rejected,
    )
    db.add(run)
    db.flush()
    for row in rows:
        item = InventoryItem(
            run_id=run.id,
            product_id=row.product_id,
            product_name=row.product_name,
            category=row.category,
            unit_price=row.unit_price,
            opening_stock=row.opening_stock,
            stock_received=row.stock_received,
            units_sold=row.units_sold,
            returns=row.returns,
            transfers_out=row.transfers_out,
            adjustments=row.adjustments,
            recorded_stock=row.recorded_stock,
            shelf_count=row.shelf_count,
            backroom_count=row.backroom_count,
            period_days=row.period_days,
            scenario=row.scenario,
        )
        needs_alert = _apply_analysis(item, settings)
        db.add(item)
        if needs_alert:
            item.alert = Alert(status="open", note="")
    if commit:
        db.commit()
    else:
        db.flush()
    db.refresh(run)
    return run


def rerun_current(db: Session) -> AnalysisRun | None:
    """Re-score the current snapshot with the latest settings.

    Alert history is preserved: alerts already being worked on are kept even if
    the new thresholds would not raise them; untouched open alerts that are no
    longer justified are removed.
    """
    run = current_run(db)
    if run is None:
        return None
    settings = get_detection_settings(db)
    items = db.scalars(
        select(InventoryItem).where(InventoryItem.run_id == run.id).options(selectinload(InventoryItem.alert))
    ).all()
    for item in items:
        needs_alert = _apply_analysis(item, settings)
        if needs_alert and item.alert is None:
            item.alert = Alert(status="open", note="")
        elif not needs_alert and item.alert is not None and item.alert.status == "open" and not item.alert.note:
            db.delete(item.alert)
    db.commit()
    return run


def items_for_run(db: Session, run_id: int) -> list[InventoryItem]:
    return list(
        db.scalars(
            select(InventoryItem)
            .where(InventoryItem.run_id == run_id)
            .options(selectinload(InventoryItem.alert))
            .order_by(InventoryItem.score.desc(), InventoryItem.product_id)
        )
    )


# ---------------------------------------------------------------------------
# History across snapshots
# ---------------------------------------------------------------------------
RECENT_WINDOW = 4  # snapshots, including the current one
RECURRING_MIN = 3  # flagged in at least this many of the recent snapshots


def runs_up_to(db: Session, run: AnalysisRun, limit: int | None = None) -> list[AnalysisRun]:
    """Snapshots up to and including `run`, oldest first (optionally only the last `limit`)."""
    runs = list(
        db.scalars(
            select(AnalysisRun)
            .where(
                (AnalysisRun.snapshot_date < run.snapshot_date)
                | ((AnalysisRun.snapshot_date == run.snapshot_date) & (AnalysisRun.id <= run.id))
            )
            .order_by(AnalysisRun.snapshot_date, AnalysisRun.id)
        )
    )
    return runs[-limit:] if limit else runs


def previous_run(db: Session, run: AnalysisRun) -> AnalysisRun | None:
    runs = runs_up_to(db, run)
    return runs[-2] if len(runs) >= 2 else None


def recurrence_map(db: Session, run: AnalysisRun, product_ids: list[str] | None = None) -> dict[str, dict]:
    """For each product: how many recent snapshots flagged it, and whether it is newly flagged.

    "New" means flagged now but not in the snapshot just before. With only one
    snapshot there is nothing to compare against, so nothing is marked new.
    """
    window = runs_up_to(db, run, RECENT_WINDOW)
    query = select(InventoryItem.run_id, InventoryItem.product_id, InventoryItem.score).where(
        InventoryItem.run_id.in_([r.id for r in window])
    )
    if product_ids is not None:
        query = query.where(InventoryItem.product_id.in_(product_ids))
    flagged: dict[str, dict[int, bool]] = {}
    for run_id, product_id, score in db.execute(query):
        flagged.setdefault(product_id, {})[run_id] = score > 0
    prev_id = window[-2].id if len(window) >= 2 else None
    result = {}
    for product_id, by_run in flagged.items():
        now = by_run.get(run.id, False)
        count = sum(1 for v in by_run.values() if v)
        result[product_id] = {
            "recent_flags": count,
            "recent_window": len(window),
            "recurring": now and count >= RECURRING_MIN,
            "new_this_snapshot": now and prev_id is not None and not by_run.get(prev_id, False),
        }
    return result


def product_history(db: Session, item: InventoryItem, limit: int = 8) -> list[dict]:
    """The product's numbers in each snapshot up to the item's own, oldest first."""
    run = db.get(AnalysisRun, item.run_id)
    runs = runs_up_to(db, run, limit)
    dates = {r.id: r.snapshot_date for r in runs}
    rows = db.scalars(
        select(InventoryItem).where(
            InventoryItem.product_id == item.product_id, InventoryItem.run_id.in_(list(dates))
        )
    ).all()
    rows = sorted(rows, key=lambda i: (dates[i.run_id], i.run_id))
    return [
        {
            "run_id": i.run_id,
            "snapshot_date": dates[i.run_id],
            "recorded_stock": i.recorded_stock,
            "expected_stock": i.expected_stock,
            "physical_stock": i.physical_stock,
            "shelf_count": i.shelf_count,
            "backroom_count": i.backroom_count,
            "finding": i.finding,
            "finding_label": FINDING_LABELS.get(i.finding, i.finding),
            "score": i.score,
            "priority": i.priority,
        }
        for i in rows
    ]


# ---------------------------------------------------------------------------
# Serialisation
# ---------------------------------------------------------------------------
NO_RECURRENCE = {"recent_flags": 0, "recent_window": 1, "recurring": False, "new_this_snapshot": False}


def serialize_item(item: InventoryItem, recurrence: dict | None = None) -> dict:
    flags = json.loads(item.flags or "[]")
    alert = item.alert
    rec = recurrence or {**NO_RECURRENCE, "recent_flags": 1 if item.score > 0 else 0}
    return {
        "id": item.id,
        "run_id": item.run_id,
        "product_id": item.product_id,
        "product_name": item.product_name,
        "category": item.category,
        "unit_price": item.unit_price,
        "opening_stock": item.opening_stock,
        "stock_received": item.stock_received,
        "units_sold": item.units_sold,
        "returns": item.returns,
        "transfers_out": item.transfers_out,
        "adjustments": item.adjustments,
        "recorded_stock": item.recorded_stock,
        "shelf_count": item.shelf_count,
        "backroom_count": item.backroom_count,
        "period_days": item.period_days,
        "scenario": item.scenario,
        "expected_stock": item.expected_stock,
        "record_gap": item.record_gap,
        "physical_stock": item.physical_stock,
        "unaccounted_units": item.unaccounted_units,
        "sales_velocity": item.sales_velocity,
        "value_at_risk": item.value_at_risk,
        "finding": item.finding,
        "finding_label": FINDING_LABELS.get(item.finding, item.finding),
        "flags": flags,
        "flag_labels": [FLAG_LABELS.get(f, f) for f in flags],
        "score": item.score,
        "priority": item.priority,
        "score_breakdown": json.loads(item.score_breakdown or "[]"),
        "reasons": json.loads(item.reasons or "[]"),
        "recommended_action": item.recommended_action,
        **rec,
        "alert": (
            {
                "id": alert.id,
                "status": alert.status,
                "resolution": alert.resolution,
                "note": alert.note,
                "updated_at": alert.updated_at,
            }
            if alert
            else None
        ),
    }


def item_with_recurrence(db: Session, item: InventoryItem) -> dict:
    run = db.get(AnalysisRun, item.run_id)
    rec = recurrence_map(db, run, [item.product_id]).get(item.product_id)
    return serialize_item(item, rec)


def run_stats(db: Session, run: AnalysisRun) -> dict:
    """Aggregate numbers for one run, computed from its stored items."""
    items = db.scalars(select(InventoryItem).where(InventoryItem.run_id == run.id)).all()
    return {
        "id": run.id,
        "snapshot_date": run.snapshot_date,
        "source_filename": run.source_filename,
        "created_at": run.created_at,
        "rows_received": run.rows_received,
        "rows_rejected": run.rows_rejected,
        "total_products": len(items),
        "flagged_products": sum(1 for i in items if i.score > 0),
        "high": sum(1 for i in items if i.priority == "High"),
        "medium": sum(1 for i in items if i.priority == "Medium"),
        "low": sum(1 for i in items if i.priority == "Low"),
        "phantom_suspects": sum(1 for i in items if i.finding == "phantom_stock_out"),
        "discrepancy_units": int(sum(i.unaccounted_units for i in items)),
        "value_at_risk": round(float(sum(i.value_at_risk for i in items)), 2),
    }


def all_runs(db: Session) -> list[dict]:
    runs = db.scalars(select(AnalysisRun).order_by(AnalysisRun.snapshot_date, AnalysisRun.id)).all()
    return [run_stats(db, r) for r in runs]


def summary(db: Session) -> dict:
    run = current_run(db)
    empty = {
        "has_data": False,
        "run": None,
        "total_products": 0,
        "requiring_verification": 0,
        "high_priority": 0,
        "open_high_priority": 0,
        "value_at_risk": 0.0,
        "recorded_total": 0,
        "expected_total": 0,
        "physical_total": 0,
        "findings": [],
        "priorities": [],
        "statuses": [],
        "recurring_products": 0,
        "new_this_snapshot": 0,
    }
    if run is None:
        return {**empty, "previous_run": None}
    prev = previous_run(db, run)
    empty["previous_run"] = run_stats(db, prev) if prev else None
    items = items_for_run(db, run.id)
    if not items:
        return {**empty, "run": run_stats(db, run)}

    finding_counts = {k: 0 for k in FINDING_ORDER}
    priority_counts = {k: 0 for k in PRIORITY_ORDER}
    status_counts = {k: 0 for k in STATUS_LABELS}
    for i in items:
        finding_counts[i.finding] = finding_counts.get(i.finding, 0) + 1
        if i.priority in priority_counts:
            priority_counts[i.priority] += 1
        if i.alert:
            status_counts[i.alert.status] += 1

    flagged = [i for i in items if i.score > 0]
    recurrence = recurrence_map(db, run)
    return {
        "previous_run": empty["previous_run"],
        "recurring_products": sum(1 for r in recurrence.values() if r["recurring"]),
        "new_this_snapshot": sum(1 for r in recurrence.values() if r["new_this_snapshot"]),
        "has_data": True,
        "run": run_stats(db, run),
        "total_products": len(items),
        "requiring_verification": len([i for i in flagged if not (i.alert and i.alert.status == "resolved")]),
        "high_priority": priority_counts["High"],
        "open_high_priority": len(
            [i for i in items if i.priority == "High" and i.alert and i.alert.status != "resolved"]
        ),
        "value_at_risk": round(sum(i.value_at_risk for i in items), 2),
        "recorded_total": sum(i.recorded_stock for i in items),
        "expected_total": sum(i.expected_stock for i in items),
        "physical_total": sum(i.physical_stock for i in items),
        "findings": [
            {"key": k, "label": FINDING_LABELS[k], "count": finding_counts[k]} for k in FINDING_ORDER
        ],
        "priorities": [{"key": k, "label": k, "count": priority_counts[k]} for k in PRIORITY_ORDER],
        "statuses": [{"key": k, "label": v, "count": status_counts[k]} for k, v in STATUS_LABELS.items()],
    }


def update_alert(db: Session, alert: Alert, status: str, resolution: str | None, note: str) -> Alert:
    alert.status = status
    alert.resolution = resolution if status == "resolved" else None
    alert.note = note
    alert.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)
    return alert
