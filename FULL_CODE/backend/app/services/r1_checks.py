"""Close the loop: what a manager finds at a flagged shelf becomes a stock entry.

The detector says WHERE to look. The original STOCKSENTRY rule engine
(reconciliation.py + detection.py) says WHAT the count means. A manager can
either enter shelf and backroom counts (the engine classifies them) or pick an
outcome directly.

engine finding        R1 outcome   what is posted
--------------------  -----------  ----------------------------------------------------------
phantom_stock_out     phantom      count entry: on-hand -> 0, reorder suggestion in whole cases
replenish_shelf       misplaced    relocation entry (on-hand unchanged): move backroom stock out
unaccounted_stock     phantom*     count entry: on-hand -> units found (*on_shelf if shelf > 0)
record_error / ledger on_shelf     count entry to the counted figure (the record was wrong)
healthy / low_shelf   on_shelf     nothing posted, the shelf cools down in the 'fresh' list
(manual) delisted     delisted     nothing posted, flagged for the range team
"""
from __future__ import annotations

import math
import threading
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import models_r1 as m
from app.database import IS_SQLITE
from app.detection import FINDING_LABELS, analyse
from app.reconciliation import InventoryInput

OUTCOMES = ("phantom", "misplaced", "on_shelf", "delisted")
COVER_DAYS = 14   # reorder target: two weeks of usual sales


class CheckError(ValueError):
    pass


_local_locks: defaultdict[tuple[str, str], threading.Lock] = defaultdict(threading.Lock)
_local_guard = threading.Lock()


@contextmanager
def shelf_lock(s: Session, store_id: str, sku_id: str):
    """One writer per shelf at a time, so two people saving at once cannot both read the
    same on-hand and write conflicting 'after' figures.

    PostgreSQL: a transaction-level advisory lock (released at commit or rollback, works
    across server processes). SQLite: a lock inside this process (the app runs one process
    on SQLite, and SQLite itself allows one writer)."""
    if IS_SQLITE:
        with _local_guard:
            lock = _local_locks[(store_id, sku_id)]
        with lock:
            yield
    else:
        s.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"shelf:{store_id}:{sku_id}"})
        yield


def _check_date(s: Session, store_id: str, sku_id: str, d: date) -> None:
    """Entries go on the ledger in date order and never in the future, so every entry's
    'before' figure is still true after later entries are added."""
    if d > datetime.now(timezone.utc).date() + timedelta(days=1):
        raise CheckError("The business date is in the future.")
    last = s.scalar(select(func.max(m.StockEntry.business_date))
                    .where(m.StockEntry.store_id == store_id, m.StockEntry.sku_id == sku_id))
    if last is not None and d < last:
        raise CheckError(f"This shelf already has an entry on {last.isoformat()}. "
                         "Entries must be added in date order; use that date or a later one.")


def current_on_hand(s: Session, store_id: str, sku_id: str, d: date) -> int | None:
    """System on-hand as the store sees it on day d: the last feed value before d,
    then any stock entries posted on or after that feed day up to d."""
    row = s.execute(
        select(m.DailyInventory.on_hand_eod, m.DailyInventory.date)
        .where(m.DailyInventory.store_id == store_id, m.DailyInventory.sku_id == sku_id,
               m.DailyInventory.date < d, m.DailyInventory.on_hand_eod.is_not(None))
        .order_by(m.DailyInventory.date.desc()).limit(1)).first()
    last = s.scalars(
        select(m.StockEntry).where(m.StockEntry.store_id == store_id, m.StockEntry.sku_id == sku_id,
                                   m.StockEntry.business_date <= d, m.StockEntry.on_hand_after.is_not(None))
        .order_by(m.StockEntry.business_date.desc(), m.StockEntry.entry_id.desc()).limit(1)).first()
    if last is not None and (row is None or last.business_date >= row[1]):
        return last.on_hand_after
    return None if row is None else int(row[0])


def classify_count(sku: m.Sku, recorded: int, shelf: int, backroom: int) -> dict:
    """Run the original rule engine on a single shelf check (no transactions in between)."""
    row = InventoryInput(product_id=sku.sku_id, product_name=sku.sku_name, opening_stock=recorded,
                         stock_received=0, units_sold=0, returns=0, transfers_out=0, recorded_stock=recorded,
                         shelf_count=shelf, backroom_count=backroom, category=sku.category,
                         unit_price=sku.unit_price_inr, period_days=1)
    a = analyse(row)
    if a.finding == "phantom_stock_out":
        outcome = "phantom"
    elif a.finding == "replenish_shelf":
        outcome = "misplaced"
    elif a.finding == "unaccounted_stock" and shelf == 0:
        outcome = "phantom"
    else:
        outcome = "on_shelf"
    return {"outcome": outcome, "finding": a.finding, "finding_label": FINDING_LABELS.get(a.finding, a.finding),
            "reasons": a.reasons, "recommended_action": a.recommended_action}


def record_check(s: Session, *, store_id: str, sku_id: str, business_date: date, outcome: str | None,
                 shelf_count: int | None, backroom_count: int | None, flag_id: int | None,
                 user_id: int | None, note: str | None) -> dict:
    sku = s.get(m.Sku, sku_id)
    if sku is None or s.get(m.Store, store_id) is None:
        raise LookupError("Unknown store or SKU.")
    flag = s.get(m.ShelfFlag, flag_id) if flag_id else None
    if flag_id and flag is None:
        raise LookupError("This flag no longer exists. Refresh the list.")
    if flag is not None and (flag.store_id != store_id or flag.sku_id != sku_id):
        raise CheckError("This flag belongs to a different shelf.")
    if (shelf_count is None) != (backroom_count is None):
        raise CheckError("Enter both the shelf count and the backroom count, or neither.")
    if outcome is None and shelf_count is None:
        raise CheckError("Enter the counts or choose what you found.")
    if flag is not None and business_date < flag.date:
        raise CheckError(f"This shelf was flagged on {flag.date.isoformat()}; a check cannot be dated before it.")
    with shelf_lock(s, store_id, sku_id):
        return _record_check(s, sku, flag, store_id=store_id, sku_id=sku_id, business_date=business_date,
                             outcome=outcome, shelf_count=shelf_count, backroom_count=backroom_count,
                             user_id=user_id, note=note)


def _record_check(s: Session, sku: m.Sku, flag: m.ShelfFlag | None, *, store_id: str, sku_id: str,
                  business_date: date, outcome: str | None, shelf_count: int | None, backroom_count: int | None,
                  user_id: int | None, note: str | None) -> dict:
    _check_date(s, store_id, sku_id, business_date)
    before = current_on_hand(s, store_id, sku_id, business_date)
    engine = None
    if shelf_count is not None:
        engine = classify_count(sku, before or 0, shelf_count, backroom_count)
        if outcome is None:
            outcome = engine["outcome"]
    if outcome not in OUTCOMES:
        raise CheckError(f"Outcome must be one of {', '.join(OUTCOMES)}.")

    entry = None
    reorder_cases = None
    counted = None if shelf_count is None else shelf_count + backroom_count
    if outcome == "phantom":
        found = counted or 0
        entry = m.StockEntry(store_id=store_id, sku_id=sku_id, business_date=business_date, entry_type="count",
                             quantity=found - (before or 0), on_hand_before=before, on_hand_after=found,
                             reason_code="phantom_stock", source="shelf_check", created_by=user_id,
                             note=note or "Shelf check: units on record were not physically present")
        rate = (flag.usual_daily_sales if flag and flag.usual_daily_sales else 0.0) or 0.0
        reorder_cases = max(1, math.ceil(max(COVER_DAYS * rate - found, 0.0) / max(sku.case_pack, 1)))
    elif outcome == "misplaced":
        entry = m.StockEntry(store_id=store_id, sku_id=sku_id, business_date=business_date, entry_type="relocation",
                             quantity=0, on_hand_before=before, on_hand_after=before, reason_code="misplaced_stock",
                             source="shelf_check", created_by=user_id,
                             note=note or "Shelf check: stock found off the shelf and moved back")
    elif outcome == "on_shelf" and counted is not None and before is not None and counted != before:
        entry = m.StockEntry(store_id=store_id, sku_id=sku_id, business_date=business_date, entry_type="count",
                             quantity=counted - before, on_hand_before=before, on_hand_after=counted,
                             reason_code="record_corrected", source="shelf_check", created_by=user_id,
                             note=note or "Shelf check: record corrected to the counted figure")
    if entry is not None:
        s.add(entry)
        s.flush()
    chk = m.ShelfCheck(flag_id=flag.flag_id if flag else None, store_id=store_id, sku_id=sku_id,
                       business_date=business_date, outcome=outcome, shelf_count=shelf_count,
                       backroom_count=backroom_count, finding=engine["finding"] if engine else None,
                       stock_entry_id=entry.entry_id if entry else None, reorder_cases=reorder_cases,
                       checked_by=user_id, note=note)
    s.add(chk)
    s.commit()
    return {
        "check_id": chk.check_id, "outcome": outcome, "engine": engine,
        "on_hand_before": before, "stock_entry_id": entry.entry_id if entry else None,
        "on_hand_after": entry.on_hand_after if entry else before,
        "reorder_suggestion": None if reorder_cases is None else {
            "cases": reorder_cases, "units": reorder_cases * sku.case_pack, "case_pack": sku.case_pack},
        "margin_recovered_per_day_inr": flag.margin_at_risk_per_day_inr
        if flag is not None and outcome in ("phantom", "misplaced") else None,
    }


def post_entry(s: Session, *, store_id: str, sku_id: str, business_date: date, entry_type: str, quantity: int,
               reason_code: str | None, note: str | None, user_id: int | None) -> m.StockEntry:
    if s.get(m.Store, store_id) is None or s.get(m.Sku, sku_id) is None:
        raise LookupError("Unknown store or SKU.")
    with shelf_lock(s, store_id, sku_id):
        _check_date(s, store_id, sku_id, business_date)
        return _post_entry(s, store_id=store_id, sku_id=sku_id, business_date=business_date, entry_type=entry_type,
                           quantity=quantity, reason_code=reason_code, note=note, user_id=user_id)


def _post_entry(s: Session, *, store_id: str, sku_id: str, business_date: date, entry_type: str, quantity: int,
                reason_code: str | None, note: str | None, user_id: int | None) -> m.StockEntry:
    before = current_on_hand(s, store_id, sku_id, business_date)
    if entry_type == "count":
        if quantity < 0:
            raise CheckError("A count cannot be negative.")
        after, qty = quantity, quantity - (before or 0)
    elif entry_type == "relocation":
        after, qty = before, 0
    else:
        qty = quantity
        after = None if before is None else before + qty
        if after is not None and after < 0:
            raise CheckError(f"This would take on-hand below zero (it is {before}).")
    e = m.StockEntry(store_id=store_id, sku_id=sku_id, business_date=business_date, entry_type=entry_type,
                     quantity=qty, on_hand_before=before, on_hand_after=after, reason_code=reason_code,
                     note=note, source="app", created_by=user_id)
    s.add(e)
    s.commit()
    return e
