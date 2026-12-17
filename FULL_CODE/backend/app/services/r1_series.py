"""Sales-vs-stock history for one shelf: everything a chart needs to make a
manager trust (or question) an alert."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models_r1 as models


def shelf_series(s: Session, store_id: str, sku_id: str, end: date, days: int = 90) -> dict:
    start = end - timedelta(days=days - 1)
    sku = s.get(models.Sku, sku_id)
    store = s.get(models.Store, store_id)
    if sku is None or store is None:
        return {}
    rows = s.execute(
        select(models.DailyInventory.date, models.DailyInventory.units_sold, models.DailyInventory.on_hand_eod,
               models.DailyInventory.on_promo)
        .where(models.DailyInventory.store_id == store_id, models.DailyInventory.sku_id == sku_id,
               models.DailyInventory.date >= start - timedelta(days=1), models.DailyInventory.date <= end)
        .order_by(models.DailyInventory.date)).all()
    points, events = [], []
    prev_oh = None
    case = max(sku.case_pack, 1)
    for d, sold, oh, promo in rows:
        if d >= start:
            points.append({"date": d, "units_sold": sold, "on_hand_eod": oh, "on_promo": bool(promo)})
        if prev_oh is not None and oh is not None and d >= start:
            unexplained = oh - prev_oh + sold
            if unexplained >= case:
                events.append({"date": d, "type": "delivery", "units": int(unexplained)})
            elif unexplained <= -1:
                kind = "count_correction" if d.day <= 3 else "adjustment_down"
                events.append({"date": d, "type": kind, "units": int(unexplained)})
        if oh is not None:
            prev_oh = oh
    flags = s.execute(
        select(models.ShelfFlag.date, models.ShelfFlag.rank, models.ShelfFlag.confidence, models.ShelfFlag.reason,
               models.ShelfFlag.predicted_type)
        .where(models.ShelfFlag.store_id == store_id, models.ShelfFlag.sku_id == sku_id,
               models.ShelfFlag.date >= start, models.ShelfFlag.date <= end + timedelta(days=1),
               models.ShelfFlag.rank <= 20)
        .order_by(models.ShelfFlag.date)).all()
    labels = []
    if store.label_split == "dev_labelled":  # public labels only; test labels are hidden
        labels = [{"date": d, "label_type": t} for d, t in s.execute(
            select(models.DevLabel.date, models.DevLabel.label_type)
            .where(models.DevLabel.store_id == store_id, models.DevLabel.sku_id == sku_id,
                   models.DevLabel.date >= start, models.DevLabel.date <= end))]
    entries = [{"date": e.business_date, "type": e.entry_type, "quantity": e.quantity, "note": e.note}
               for e in s.scalars(select(models.StockEntry).where(
                   models.StockEntry.store_id == store_id, models.StockEntry.sku_id == sku_id,
                   models.StockEntry.business_date >= start))]
    checks = [{"date": c.business_date, "outcome": c.outcome, "finding": c.finding,
               "shelf_count": c.shelf_count, "backroom_count": c.backroom_count}
              for c in s.scalars(select(models.ShelfCheck).where(
                  models.ShelfCheck.store_id == store_id, models.ShelfCheck.sku_id == sku_id,
                  models.ShelfCheck.business_date >= start))]
    return {
        "store": {"store_id": store.store_id, "store_name": store.store_name, "format": store.format},
        "sku": {"sku_id": sku.sku_id, "sku_name": sku.sku_name, "category": sku.category,
                "unit_price_inr": sku.unit_price_inr, "unit_margin_inr": sku.unit_margin_inr,
                "case_pack": sku.case_pack},
        "start": start, "end": end, "points": points, "events": events,
        "flags": [{"date": d, "rank": r, "confidence": c, "reason": rs, "predicted_type": pt}
                  for d, r, c, rs, pt in flags],
        "labels": labels, "stock_entries": entries, "shelf_checks": checks,
    }
