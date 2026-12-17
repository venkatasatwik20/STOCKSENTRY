"""Demo data management: load the synthetic snapshots or wipe everything."""
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import Alert, AnalysisRun, InventoryItem
from app.services.analysis import create_run
from app.services.csv_import import parse_inventory_csv

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
SAMPLE_FILE = BACKEND_DIR / "sample_inventory.csv"
HISTORY_FILES = [BACKEND_DIR / "sample_data" / f"week_{n}.csv" for n in (1, 2, 3)]
INVALID_SAMPLE_FILE = BACKEND_DIR / "sample_data" / "invalid_inventory.csv"

# The synthetic snapshots are dated on consecutive Mondays ending at this date.
LATEST_SNAPSHOT = date(2026, 11, 30)


def clear_all(db: Session, commit: bool = True) -> None:
    db.execute(delete(Alert))
    db.execute(delete(InventoryItem))
    db.execute(delete(AnalysisRun))
    if commit:
        db.commit()


def load_demo(db: Session) -> int:
    """Replace all data with the synthetic history + latest snapshot. Returns run count.

    One transaction: if anything fails part-way, the previous data is kept untouched.
    """
    files = HISTORY_FILES + [SAMPLE_FILE]
    try:
        clear_all(db, commit=False)
        for offset, path in enumerate(files):
            snapshot = LATEST_SNAPSHOT - timedelta(weeks=len(files) - 1 - offset)
            parsed = parse_inventory_csv(path.read_bytes())
            create_run(
                db,
                parsed.rows,
                filename=f"{path.name} (synthetic demo)",
                snapshot_date=snapshot,
                rows_received=parsed.rows_received,
                rows_rejected=len({e.row for e in parsed.errors}),
                commit=False,
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return len(files)
