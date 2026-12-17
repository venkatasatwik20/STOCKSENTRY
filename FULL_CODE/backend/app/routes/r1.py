"""R1 endpoints: the chain, the daily 'go check this shelf' lists, shelf charts,
shelf checks, the stock-entry ledger and the evidence reports.

Reads: signed-in users, or anyone when STOCKSENTRY_PUBLIC_READ=true.
Writes: signed-in users only; store managers only for their own store.
"""
from __future__ import annotations

import json
import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models_r1 as m
from app.auth import check_store_access, current_user, reader, require_roles
from app.config import settings
from app.database import get_db
from app.schemas_r1 import ShelfCheckIn, StockEntryIn
from app.services import r1_checks, r1_lists, r1_series

router = APIRouter(prefix="/api/r1", tags=["r1"])
audit = logging.getLogger("stocksentry.audit")
STORE = Path(pattern=r"^STR-[A-Z0-9]{2,8}$")
SKU = Path(pattern=r"^SKU-[A-Z0-9]{2,8}$")
REPORTS = {"dev-score": "metrics.json", "impact": "impact.json", "asof-audit": "asof_audit.json",
           "feature-importance": "feature_importance.json", "ml-validation": "ml_validation.json"}


def _row(obj, table) -> dict:
    return {c.name: getattr(obj, c.name) for c in table.columns}


def _store(db: Session, store_id: str) -> m.Store:
    st = db.get(m.Store, store_id)
    if st is None:
        raise HTTPException(status_code=404, detail="Unknown store.")
    return st


# ----------------------------------------------------------------- reference
@router.get("/stores")
def stores(user: m.User | None = Depends(reader), db: Session = Depends(get_db)):
    q = select(m.Store).order_by(m.Store.store_id)
    if user is not None and user.role == "store_manager":
        q = q.where(m.Store.store_id == user.store_id)
    return [_row(s, m.Store.__table__) for s in db.scalars(q)]


@router.get("/skus")
def skus(q: str | None = Query(None, max_length=60), category: str | None = Query(None, max_length=60),
         limit: int = Query(50, ge=1, le=800), _: m.User | None = Depends(reader), db: Session = Depends(get_db)):
    stmt = select(m.Sku)
    if q:
        stmt = stmt.where(m.Sku.sku_name.ilike(f"%{q}%") | (m.Sku.sku_id == q.upper()))
    if category:
        stmt = stmt.where(m.Sku.category == category)
    return [_row(s, m.Sku.__table__) for s in db.scalars(stmt.order_by(m.Sku.sku_id).limit(limit))]


# --------------------------------------------------------------------- lists
@router.get("/stores/{store_id}/lists")
def list_dates(store_id: str = STORE, user: m.User | None = Depends(reader), db: Session = Depends(get_db)):
    _store(db, store_id)
    check_store_access(user, store_id)
    return r1_lists.available_dates(db, store_id)


@router.get("/stores/{store_id}/lists/{day}")
def daily_list(day: date, store_id: str = STORE, mode: str = Query("official", pattern="^(official|fresh)$"),
               cooldown_days: int = Query(7, ge=1, le=60), user: m.User | None = Depends(reader),
               db: Session = Depends(get_db)):
    """The morning list (max 20). mode=fresh rotates out shelves already checked in the last cooldown_days."""
    _store(db, store_id)
    check_store_access(user, store_id)
    res = r1_lists.daily_list(db, store_id, day, mode, cooldown_days)
    if not res["items"] and day not in set(r1_lists.available_dates(db, store_id)):
        raise HTTPException(status_code=404, detail="There is no list for this day. Lists cover 2026-06-04 to 2026-09-30.")
    return res


@router.get("/chain/{day}")
def chain_overview(day: date, user: m.User | None = Depends(reader), db: Session = Depends(get_db)):
    """One line per store for an area manager: flags, new today, rupees at risk."""
    if user is not None and user.role == "store_manager":
        raise HTTPException(status_code=403, detail="The chain view is for area managers.")
    if not db.scalar(select(m.ShelfFlag.flag_id).where(m.ShelfFlag.date == day).limit(1)):
        raise HTTPException(status_code=404, detail="There is no list for this day. Lists cover 2026-06-04 to 2026-09-30.")
    out = []
    for st in db.scalars(select(m.Store).order_by(m.Store.store_id)):
        lst = r1_lists.daily_list(db, st.store_id, day)
        out.append({"store_id": st.store_id, "store_name": st.store_name, "format": st.format, "city": st.city,
                    "label_split": st.label_split, "n_flags": len(lst["items"]),
                    "n_new_today": lst.get("n_new_today", 0),
                    "margin_at_risk_per_day_inr": lst.get("margin_at_risk_per_day_inr", 0.0),
                    "top_reason": lst["items"][0]["reason"] if lst["items"] else None})
    return out


# -------------------------------------------------------------------- charts
@router.get("/stores/{store_id}/skus/{sku_id}/series")
def shelf_series(end: date, store_id: str = STORE, sku_id: str = SKU, days: int = Query(90, ge=7, le=210),
                 user: m.User | None = Depends(reader), db: Session = Depends(get_db)):
    """Sales vs system stock for one shelf, with deliveries, count corrections, flags and checks."""
    check_store_access(user, store_id)
    res = r1_series.shelf_series(db, store_id, sku_id, end, days)
    if not res:
        raise HTTPException(status_code=404, detail="Unknown store or SKU.")
    return res


@router.get("/stores/{store_id}/skus/{sku_id}/on-hand")
def on_hand(day: date, store_id: str = STORE, sku_id: str = SKU, user: m.User | None = Depends(reader),
            db: Session = Depends(get_db)):
    check_store_access(user, store_id)
    return {"store_id": store_id, "sku_id": sku_id, "date": day,
            "system_on_hand": r1_checks.current_on_hand(db, store_id, sku_id, day)}


# ------------------------------------------------------------- shelf checks
@router.post("/shelf-checks", status_code=201)
def create_check(body: ShelfCheckIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    """Record what the manager found. Give shelf and backroom counts and the rule engine decides,
    or give the outcome directly. A wrong record is corrected with a stock entry."""
    check_store_access(user, body.store_id)
    try:
        res = r1_checks.record_check(db, store_id=body.store_id, sku_id=body.sku_id,
                                     business_date=body.business_date, outcome=body.outcome,
                                     shelf_count=body.shelf_count, backroom_count=body.backroom_count,
                                     flag_id=body.flag_id, user_id=user.id, note=body.note)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from None
    except r1_checks.CheckError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    audit.info("User %s checked %s/%s: %s", user.id, body.store_id, body.sku_id, res["outcome"])
    return res


@router.get("/shelf-checks")
def list_checks(store_id: str | None = Query(None, pattern=r"^STR-[A-Z0-9]{2,8}$"), limit: int = Query(100, ge=1, le=1000),
                user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "store_manager":
        store_id = user.store_id
    stmt = select(m.ShelfCheck).order_by(m.ShelfCheck.check_id.desc()).limit(limit)
    if store_id:
        stmt = stmt.where(m.ShelfCheck.store_id == store_id)
    return [_row(r, m.ShelfCheck.__table__) for r in db.scalars(stmt)]


# ------------------------------------------------------------ stock entries
@router.post("/stock-entries", status_code=201)
def create_entry(body: StockEntryIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    """The stock-entry write path. For entry_type=count, quantity is the units physically found."""
    check_store_access(user, body.store_id)
    try:
        e = r1_checks.post_entry(db, store_id=body.store_id, sku_id=body.sku_id, business_date=body.business_date,
                                 entry_type=body.entry_type, quantity=body.quantity, reason_code=body.reason_code,
                                 note=body.note, user_id=user.id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from None
    except r1_checks.CheckError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    audit.info("User %s posted a %s entry for %s/%s", user.id, body.entry_type, body.store_id, body.sku_id)
    return _row(e, m.StockEntry.__table__)


@router.get("/stock-entries")
def list_entries(store_id: str | None = Query(None, pattern=r"^STR-[A-Z0-9]{2,8}$"),
                 sku_id: str | None = Query(None, pattern=r"^SKU-[A-Z0-9]{2,8}$"), limit: int = Query(100, ge=1, le=1000),
                 user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "store_manager":
        store_id = user.store_id
    stmt = select(m.StockEntry).order_by(m.StockEntry.entry_id.desc()).limit(limit)
    if store_id:
        stmt = stmt.where(m.StockEntry.store_id == store_id)
    if sku_id:
        stmt = stmt.where(m.StockEntry.sku_id == sku_id)
    return [_row(r, m.StockEntry.__table__) for r in db.scalars(stmt)]


# ------------------------------------------------------------------ reports
@router.get("/reports/{name}")
def report(name: str = Path(pattern="^(dev-score|impact|asof-audit|feature-importance|ml-validation)$"),
           _: m.User | None = Depends(reader)):
    """Evidence for the jury: official dev score, rupee impact (arithmetic shown), as-of audit, feature importance,
    and the independent ML checks (time and store forward validation, type confusion)."""
    p = settings.r1_bundle / "reports" / REPORTS[name]
    if not p.exists():
        raise HTTPException(status_code=404, detail="This report has not been generated yet.")
    return json.loads(p.read_text())


@router.post("/admin/reload", status_code=202)
def reload_bundle(admin: m.User = Depends(require_roles("admin"))):
    """Reload the lists and history from the bundle after a new detector run (keeps checks and entries)."""
    from app.services.r1_bundle import load_bundle
    res = load_bundle(replace=True)
    audit.info("Admin %s reloaded the R1 bundle", admin.id)
    return res
