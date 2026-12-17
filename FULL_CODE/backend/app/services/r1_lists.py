"""Daily 'go check this shelf' lists, with optional rotation.

mode="official": exactly the detector's top 20 (this is what submission/ holds).
mode="fresh":    the same ranking, but shelves a manager already checked recently
                 are rotated out (on_shelf / delisted verdicts cool down for
                 `cooldown_days`; a fixed phantom or misplaced shelf is not
                 re-flagged until fresh evidence builds up) and the next-best
                 reserve candidates (ranks 21-40) move up.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models_r1 as models

K = 20


def latest_run_id(s: Session) -> int | None:
    return s.scalar(select(func.max(models.ModelRun.run_id)))


def available_dates(s: Session, store_id: str) -> list[date]:
    run = latest_run_id(s)
    q = (select(models.ShelfFlag.date).where(models.ShelfFlag.run_id == run, models.ShelfFlag.store_id == store_id)
         .distinct().order_by(models.ShelfFlag.date))
    return list(s.scalars(q))


def _flags(s: Session, run: int, store_id: str, d: date):
    q = (select(models.ShelfFlag, models.Sku)
         .join(models.Sku, models.Sku.sku_id == models.ShelfFlag.sku_id)
         .where(models.ShelfFlag.run_id == run, models.ShelfFlag.store_id == store_id, models.ShelfFlag.date == d)
         .order_by(models.ShelfFlag.rank))
    return s.execute(q).all()


def _suppressed(s: Session, store_id: str, d: date, cooldown_days: int) -> dict[str, str]:
    """SKUs checked in the last `cooldown_days` before d -> latest outcome."""
    q = (select(models.ShelfCheck.sku_id, models.ShelfCheck.outcome, models.ShelfCheck.business_date)
         .where(models.ShelfCheck.store_id == store_id,
                models.ShelfCheck.business_date < d,
                models.ShelfCheck.business_date >= d - timedelta(days=cooldown_days))
         .order_by(models.ShelfCheck.business_date))
    return {sku: outcome for sku, outcome, _ in s.execute(q)}


def daily_list(s: Session, store_id: str, d: date, mode: str = "official", cooldown_days: int = 7) -> dict:
    run = latest_run_id(s)
    if run is None:
        return {"store_id": store_id, "date": d, "mode": mode, "items": [], "rotated_out": []}
    rows = _flags(s, run, store_id, d)
    yesterday = {f.sku_id for f, _ in _flags(s, run, store_id, d - timedelta(days=1)) if f.rank <= K}
    rotated: list[dict] = []
    if mode == "fresh":
        sup = _suppressed(s, store_id, d, cooldown_days)
        keep = []
        for f, sku in rows:
            if f.sku_id in sup:
                rotated.append({"sku_id": f.sku_id, "last_outcome": sup[f.sku_id], "model_rank": f.rank})
            else:
                keep.append((f, sku))
        rows = keep
    else:
        rows = [(f, sku) for f, sku in rows if f.rank <= K]
    items = []
    for i, (f, sku) in enumerate(rows[:K], start=1):
        items.append({
            "flag_id": f.flag_id, "rank": i, "model_rank": f.rank, "sku_id": f.sku_id, "sku_name": sku.sku_name,
            "category": sku.category, "confidence": f.confidence, "reason": f.reason,
            "predicted_type": f.predicted_type,
            "type_probabilities": {"phantom": f.p_phantom, "misplaced": f.p_misplaced, "delisted": f.p_delisted},
            "days_without_sale": f.days_without_sale, "system_on_hand": f.system_on_hand,
            "usual_daily_sales": f.usual_daily_sales, "unit_price_inr": sku.unit_price_inr,
            "margin_at_risk_per_day_inr": f.margin_at_risk_per_day_inr,
            "new_today": f.sku_id not in yesterday,
        })
    return {"store_id": store_id, "date": d, "mode": mode, "run_id": run,
            "n_new_today": sum(it["new_today"] for it in items),
            "margin_at_risk_per_day_inr": round(sum(it["margin_at_risk_per_day_inr"] * it["confidence"] for it in items), 2),
            "items": items, "rotated_out": rotated}
