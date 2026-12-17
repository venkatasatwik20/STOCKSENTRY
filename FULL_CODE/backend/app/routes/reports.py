"""CSV exports. Generated from the same stored rows the dashboard shows."""
import csv
import io
import json
import re
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import reader
from app.detection import FINDING_LABELS
from app.services.analysis import all_runs, current_run, items_for_run

router = APIRouter(prefix="/api/reports", tags=["reports"])

DISCREPANCY_COLUMNS = [
    "product_id", "product_name", "category", "recorded_stock", "expected_stock", "shelf_count",
    "backroom_count", "physical_stock", "unaccounted_units", "value_at_risk_estimate", "finding",
    "priority_score", "priority", "alert_status", "resolution", "reason_for_alert",
    "recommended_action", "note",
]


FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r", "\n")
PLAIN_NUMBER = re.compile(r"[+-]?\d+(\.\d+)?")


def _safe_cell(value):
    """Stop spreadsheet apps from running text such as =HYPERLINK(...) as a formula.

    Text that starts with a formula character gets a leading apostrophe, the
    standard CSV-injection defence. Real numbers (including negatives) are kept.
    """
    if not isinstance(value, str) or not value.startswith(FORMULA_TRIGGERS):
        return value
    if PLAIN_NUMBER.fullmatch(value):  # e.g. "-12" or "-3.50": a real number, keep it
        return value
    return "'" + value


def _csv_response(rows: list[list], header: list[str], filename: str) -> StreamingResponse:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows([[_safe_cell(c) for c in row] for row in rows])
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/discrepancies.csv", dependencies=[Depends(reader)])
def export_discrepancies(
    priority: list[Literal["High", "Medium", "Low", "None"]] = Query(default=[], max_length=4),
    status: list[Literal["open", "investigating", "resolved", "none"]] = Query(default=[], max_length=4),
    include_all: bool = False,
    db: Session = Depends(get_db),
):
    """Flagged products (or every product with include_all=true) for the current snapshot."""
    run = current_run(db)
    if run is None:
        raise HTTPException(status_code=409, detail="There is no data to export yet.")
    rows = []
    for item in items_for_run(db, run.id):
        if not include_all and item.score == 0:
            continue
        if priority and item.priority not in priority:
            continue
        alert_status = item.alert.status if item.alert else "none"
        if status and alert_status not in status:
            continue
        reason = " ".join(json.loads(item.reasons)[2:])  # the finding-specific sentence(s)
        rows.append([
            item.product_id, item.product_name, item.category, item.recorded_stock, item.expected_stock,
            item.shelf_count, item.backroom_count, item.physical_stock, item.unaccounted_units,
            f"{item.value_at_risk:.2f}", FINDING_LABELS.get(item.finding, item.finding), item.score,
            item.priority, alert_status, (item.alert.resolution if item.alert else "") or "", reason,
            item.recommended_action, (item.alert.note if item.alert else "") or "",
        ])
    name = "all_products" if include_all else "discrepancies"
    return _csv_response(rows, DISCREPANCY_COLUMNS, f"stocksentry_{name}_{run.snapshot_date.isoformat()}.csv")


@router.get("/runs.csv", dependencies=[Depends(reader)])
def export_runs(db: Session = Depends(get_db)):
    runs = all_runs(db)
    if not runs:
        raise HTTPException(status_code=409, detail="There is no data to export yet.")
    header = ["snapshot_date", "source_file", "products", "flagged", "high", "medium", "low",
              "phantom_suspects", "unaccounted_units", "value_at_risk_estimate"]
    rows = [[r["snapshot_date"].isoformat(), r["source_filename"], r["total_products"], r["flagged_products"],
             r["high"], r["medium"], r["low"], r["phantom_suspects"], r["discrepancy_units"],
             f'{r["value_at_risk"]:.2f}'] for r in runs]
    return _csv_response(rows, header, f"stocksentry_snapshot_history_{date.today().isoformat()}.csv")
