"""Inventory snapshot endpoints: upload, list, detail, sample downloads."""
import logging
import re
from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.auth import reader, require_roles
from app.models import InventoryItem
from app.schemas import HistoryPoint, ItemOut, UploadResult
from app.services.analysis import (
    create_run,
    current_run,
    item_with_recurrence,
    items_for_run,
    product_history,
    recurrence_map,
    run_stats,
    serialize_item,
)
from app.services.csv_import import MAX_FILE_BYTES, CsvFormatError, parse_inventory_csv
from app.services.demo import INVALID_SAMPLE_FILE, SAMPLE_FILE

log = logging.getLogger("stocksentry")
audit = logging.getLogger("stocksentry.audit")
router = APIRouter(prefix="/api", tags=["inventory"])

MAX_UPLOAD_BODY_BYTES = MAX_FILE_BYTES + 256 * 1024  # the file plus multipart overhead
MAX_DB_ID = 2**31 - 1


def safe_filename(raw: str | None) -> str:
    """Keep only a short, printable base name. The name is stored and shown, never used as a path."""
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return (name or "upload.csv")[-120:]


@router.get("/items", response_model=list[ItemOut], dependencies=[Depends(reader)])
def list_items(db: Session = Depends(get_db)):
    """All products of the current snapshot, highest priority first."""
    run = current_run(db)
    if run is None:
        return []
    recurrence = recurrence_map(db, run)
    return [serialize_item(i, recurrence.get(i.product_id)) for i in items_for_run(db, run.id)]


@router.get("/items/{item_id}", response_model=ItemOut, dependencies=[Depends(reader)])
def get_item(item_id: int = Path(ge=1, le=MAX_DB_ID), db: Session = Depends(get_db)):
    item = db.get(InventoryItem, item_id, options=[selectinload(InventoryItem.alert)])
    if item is None:
        raise HTTPException(status_code=404, detail="That product record no longer exists.")
    return item_with_recurrence(db, item)


@router.get("/items/{item_id}/history", response_model=list[HistoryPoint], dependencies=[Depends(reader)])
def get_item_history(item_id: int = Path(ge=1, le=MAX_DB_ID), db: Session = Depends(get_db)):
    """The same product in each snapshot up to this one (at most 8), oldest first."""
    item = db.get(InventoryItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="That product record no longer exists.")
    return product_history(db, item)


@router.post("/upload", response_model=UploadResult, max_body_size=MAX_UPLOAD_BODY_BYTES,
             dependencies=[Depends(require_roles("admin", "area_manager", "store_manager"))])
async def upload_inventory(
    file: UploadFile = File(...),
    snapshot_date: date | None = Form(default=None),
    db: Session = Depends(get_db),
):
    """Validate a CSV, reconcile and score every valid row, and store it as the newest snapshot."""
    filename = safe_filename(file.filename)
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=422, detail="Only .csv files can be imported.")
    # Read at most one byte past the limit, so an oversized file is never held in full.
    content = await file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="The file is larger than 2 MB. Split it into smaller snapshots.")
    try:
        parsed = parse_inventory_csv(content)
    except CsvFormatError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    errors = [e.__dict__ for e in parsed.errors]
    rejected_rows = len({e.row for e in parsed.errors})
    if not parsed.rows:
        raise HTTPException(
            status_code=422,
            detail={"message": "No valid rows found. Fix the errors below and upload again.", "errors": errors},
        )

    snap = snapshot_date or date.today()
    if snap > date.today() + timedelta(days=1):
        raise HTTPException(status_code=422, detail="The count date cannot be in the future.")
    latest = current_run(db)
    if latest is not None and snap < latest.snapshot_date:
        raise HTTPException(
            status_code=422,
            detail=f"Snapshot date must be on or after the current snapshot ({latest.snapshot_date.isoformat()}).",
        )

    try:
        run = create_run(db, parsed.rows, filename, snap, parsed.rows_received, rejected_rows)
    except Exception:  # never leak internals to the browser
        db.rollback()
        log.exception("Failed to store upload %s", filename)
        raise HTTPException(status_code=500, detail="The file was valid but could not be saved. Try again.")

    audit.info("Snapshot %s imported: %s rows accepted, %s rejected", run.id, len(parsed.rows), rejected_rows)
    stats = run_stats(db, run)
    return {
        "run": stats,
        "rows_received": parsed.rows_received,
        "rows_imported": len(parsed.rows),
        "rows_rejected": rejected_rows,
        "errors": errors,
        "flagged_products": stats["flagged_products"],
        "high_priority": stats["high"],
    }


@router.get("/sample-csv")
def download_sample():
    return FileResponse(SAMPLE_FILE, media_type="text/csv", filename="stocksentry_sample_inventory_SYNTHETIC.csv")


@router.get("/sample-csv/invalid")
def download_invalid_sample():
    return FileResponse(
        INVALID_SAMPLE_FILE, media_type="text/csv", filename="stocksentry_invalid_example_SYNTHETIC.csv"
    )
