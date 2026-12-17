"""Dashboard aggregates, run history, settings and demo-data controls."""
import logging
import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import env_bool
from app.database import get_db
from app.auth import reader, require_roles
from app.detection import FLAG_LABELS, analyse
from app.reconciliation import InventoryInput
from app.schemas import AnalyseRequest, AnalyseResult, MessageOut, RunOut, SettingsOut, SettingsUpdate, SummaryOut
from app.services.analysis import all_runs, get_detection_settings, get_settings_dict, rerun_current, save_settings, summary
from app.services.demo import clear_all, load_demo

router = APIRouter(prefix="/api", tags=["dashboard"])
audit = logging.getLogger("stocksentry.audit")


@router.get("/summary", response_model=SummaryOut, dependencies=[Depends(reader)])
def get_summary(db: Session = Depends(get_db)):
    return summary(db)


@router.get("/runs", response_model=list[RunOut], dependencies=[Depends(reader)])
def get_runs(db: Session = Depends(get_db)):
    """Every snapshot, oldest first. Feeds the discrepancy trend chart."""
    return all_runs(db)


@router.post("/analysis/rerun", response_model=MessageOut, dependencies=[Depends(require_roles("admin"))])
def rerun(db: Session = Depends(get_db)):
    run = rerun_current(db)
    if run is None:
        raise HTTPException(status_code=409, detail="There is no snapshot to analyse yet.")
    return {"message": "Analysis re-run with the current settings."}


@router.post("/analyse", response_model=AnalyseResult)
def analyse_one(body: AnalyseRequest, db: Session = Depends(get_db)):
    """Run the detection engine on one row and return the result. Nothing is stored."""
    result = analyse(InventoryInput(**body.model_dump()), get_detection_settings(db))
    rec = result.reconciliation
    return {
        "expected_stock": rec.expected_stock,
        "record_gap": rec.record_gap,
        "physical_stock": rec.physical_stock,
        "unaccounted_units": result.unaccounted_units,
        "sales_velocity": rec.sales_velocity,
        "value_at_risk": result.value_at_risk,
        "finding": result.finding,
        "finding_label": result.finding_label,
        "flags": result.flags,
        "flag_labels": [FLAG_LABELS[f] for f in result.flags],
        "score": result.score,
        "priority": result.priority,
        "score_breakdown": [f.__dict__ for f in result.breakdown],
        "reasons": result.reasons,
        "recommended_action": result.recommended_action,
    }


@router.get("/settings", response_model=SettingsOut, dependencies=[Depends(reader)])
def read_settings(db: Session = Depends(get_db)):
    s = get_settings_dict(db)
    return {
        "tolerance_units": int(s["tolerance_units"]),
        "high_threshold": int(s["high_threshold"]),
        "medium_threshold": int(s["medium_threshold"]),
        "currency": s["currency"],
    }


@router.put("/settings", response_model=SettingsOut, dependencies=[Depends(require_roles("admin"))])
def write_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    if body.medium_threshold >= body.high_threshold:
        raise HTTPException(status_code=422, detail="The Medium threshold must be lower than the High threshold.")
    save_settings(db, {k: str(v) for k, v in body.model_dump().items()})
    audit.info("Detection settings changed: %s", body.model_dump())
    rerun_current(db)  # keep stored scores consistent with the new thresholds
    return read_settings(db)


def _require_demo_controls() -> None:
    """Reset and clear wipe every snapshot. A public deployment can turn them off
    with STOCKSENTRY_DEMO_CONTROLS=false (there is no sign-in in this prototype)."""
    # Read at request time so an operator can switch it off without a code change.
    if not env_bool(os.environ, "STOCKSENTRY_DEMO_CONTROLS", True):
        raise HTTPException(status_code=403, detail="Resetting or clearing data is turned off on this server.")


@router.post("/demo/reset", response_model=MessageOut, dependencies=[Depends(require_roles("admin"))])
def reset_demo(db: Session = Depends(get_db)):
    _require_demo_controls()
    count = load_demo(db)
    audit.info("All data replaced with the synthetic demo (%s snapshots)", count)
    return {"message": f"Synthetic demo data loaded ({count} weekly snapshots)."}


@router.post("/demo/clear", response_model=MessageOut, dependencies=[Depends(require_roles("admin"))])
def clear_data(db: Session = Depends(get_db)):
    _require_demo_controls()
    clear_all(db)
    audit.info("All inventory data cleared")
    return {"message": "All inventory data cleared."}
