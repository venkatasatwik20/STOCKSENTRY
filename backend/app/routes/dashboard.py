"""Dashboard aggregates, run history, settings and demo-data controls."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import MessageOut, RunOut, SettingsOut, SettingsUpdate, SummaryOut
from app.services.analysis import all_runs, get_settings_dict, rerun_current, save_settings, summary
from app.services.demo import clear_all, load_demo

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/summary", response_model=SummaryOut)
def get_summary(db: Session = Depends(get_db)):
    return summary(db)


@router.get("/runs", response_model=list[RunOut])
def get_runs(db: Session = Depends(get_db)):
    """Every snapshot, oldest first. Feeds the discrepancy trend chart."""
    return all_runs(db)


@router.post("/analysis/rerun", response_model=MessageOut)
def rerun(db: Session = Depends(get_db)):
    run = rerun_current(db)
    if run is None:
        raise HTTPException(status_code=409, detail="There is no snapshot to analyse yet.")
    return {"message": "Analysis re-run with the current settings."}


@router.get("/settings", response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db)):
    s = get_settings_dict(db)
    return {
        "tolerance_units": int(s["tolerance_units"]),
        "high_threshold": int(s["high_threshold"]),
        "medium_threshold": int(s["medium_threshold"]),
        "currency": s["currency"],
    }


@router.put("/settings", response_model=SettingsOut)
def write_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    if body.medium_threshold >= body.high_threshold:
        raise HTTPException(status_code=422, detail="The Medium threshold must be lower than the High threshold.")
    save_settings(db, {k: str(v) for k, v in body.model_dump().items()})
    rerun_current(db)  # keep stored scores consistent with the new thresholds
    return read_settings(db)


@router.post("/demo/reset", response_model=MessageOut)
def reset_demo(db: Session = Depends(get_db)):
    count = load_demo(db)
    return {"message": f"Synthetic demo data loaded ({count} weekly snapshots)."}


@router.post("/demo/clear", response_model=MessageOut)
def clear_data(db: Session = Depends(get_db)):
    clear_all(db)
    return {"message": "All inventory data cleared."}
