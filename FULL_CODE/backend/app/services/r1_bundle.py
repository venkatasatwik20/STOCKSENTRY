"""Load the R1 serving bundle (built by FULL_CODE/detector/tools/build_bundle.py) into the database.

    python -m app.services.r1_bundle          # from FULL_CODE/backend: (re)load into the configured database

Runs at start-up when the stores table is empty (STOCKSENTRY_LOAD_R1=true), and in the
Docker build so a deployed server starts with the data already in place.
Never touches the workflow tables (users, stock_entries, shelf_checks) except
to detach checks from flags when the flags are replaced.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from app import models_r1 as m
from app.config import settings
from app.database import SessionLocal, engine, init_db

log = logging.getLogger("stocksentry")
CHUNK = 10_000      # rows per INSERT batch (small: Python row dicts are memory-hungry)
BATCH = 20_000      # rows of daily_inventory held in memory at once


def _records(df: pd.DataFrame) -> list[dict]:
    return df.astype(object).where(pd.notna(df), None).to_dict("records")


def _bulk(conn, table, df: pd.DataFrame) -> None:
    for i in range(0, len(df), CHUNK):
        conn.execute(insert(table), _records(df.iloc[i:i + CHUNK]))


def _pg_copy(conn, table: str, cols: list[str]):
    """On PostgreSQL return a writer that streams a batch with COPY (CSV), in the same
    transaction; on SQLite return None (plain INSERTs are used)."""
    if conn.dialect.name != "postgresql":
        return None
    raw = conn.connection.driver_connection          # the psycopg connection of this transaction
    stmt = f"COPY {table} ({', '.join(cols)}) FROM STDIN WITH (FORMAT csv)"

    def write(batch) -> None:
        import io

        import pyarrow as pa
        import pyarrow.compute as pc
        import pyarrow.csv as pacsv
        date_col = batch.column("date")
        if pa.types.is_timestamp(date_col.type):
            date_col = pc.cast(date_col, pa.date32())
        t = pa.table({"store_id": batch.column("store_id"), "sku_id": batch.column("sku_id"), "date": date_col,
                      "units_sold": batch.column("units_sold"), "on_hand_eod": batch.column("on_hand_eod"),
                      "on_promo": pc.cast(batch.column("on_promo"), pa.bool_())}).select(cols)
        buf = io.BytesIO()
        pacsv.write_csv(t, buf, pacsv.WriteOptions(include_header=False, quoting_style="needed"))
        with raw.cursor() as cur, cur.copy(stmt) as cp:
            cp.write(buf.getvalue())
    return write


def is_loaded(db: Session) -> bool:
    return bool(db.scalar(select(func.count()).select_from(m.Store)))


def load_bundle(bundle: Path | None = None, replace: bool = False) -> dict:
    bundle = Path(bundle or settings.r1_bundle)
    if not (bundle / "manifest.json").exists():
        log.warning("R1 bundle not found at %s: the R1 screens will be empty", bundle)
        return {"loaded": False}
    t0 = time.time()
    manifest = json.loads((bundle / "manifest.json").read_text())
    with engine.begin() as conn:
        if replace:
            conn.execute(update(m.ShelfCheck).values(flag_id=None))
            for t in (m.ShelfFlag, m.ModelRun, m.DevLabel, m.DailyInventory):
                conn.execute(delete(t))
        if not conn.scalar(select(func.count()).select_from(m.Store)):
            st = pd.read_csv(bundle / "stores.csv", parse_dates=["opening_date"])
            st["opening_date"] = st["opening_date"].dt.date
            _bulk(conn, m.Store.__table__, st)
            _bulk(conn, m.Sku.__table__, pd.read_csv(bundle / "skus.csv"))
        # Streamed in batches so the first load fits a 512 MB host.
        n_daily = 0
        pf = pq.ParquetFile(bundle / "daily_inventory.parquet")
        cols = ["store_id", "sku_id", "date", "units_sold", "on_hand_eod", "on_promo"]
        copy = _pg_copy(conn, "daily_inventory", cols)
        for batch in pf.iter_batches(batch_size=BATCH, columns=cols):
            if copy is not None:
                copy(batch)
            else:
                rows = batch.to_pylist()
                for r in rows:
                    r["date"] = r["date"].date() if hasattr(r["date"], "date") else r["date"]
                    r["on_promo"] = bool(r["on_promo"])
                conn.execute(insert(m.DailyInventory.__table__), rows)
            n_daily += batch.num_rows
        lab = pd.read_parquet(bundle / "dev_labels.parquet")
        lab["date"] = lab["date"].dt.date
        _bulk(conn, m.DevLabel.__table__, lab[["store_id", "sku_id", "date", "label_type", "episode_id"]])
        metrics = {}
        if (bundle / "reports" / "metrics.json").exists():
            metrics = json.loads((bundle / "reports" / "metrics.json").read_text())
        run_id = conn.execute(insert(m.ModelRun).values(
            model_version=manifest["model_version"],
            data_last_day=pd.Timestamp(manifest["data_last_day"]).date(),
            dev_precision_at_20=metrics.get("dev", {}).get("primary_score"),
            notes="LightGBM detector + type classifier, leave-stores-out dev check")).inserted_primary_key[0]
        f = pd.read_parquet(bundle / "flags.parquet")
        out = pd.DataFrame({
            "run_id": run_id, "date": f["date"].dt.date, "store_id": f["store_id"], "sku_id": f["sku_id"],
            "rank": f["rank"].astype(int), "confidence": f["confidence"].astype(float), "reason": f["reason"],
            "predicted_type": f["predicted_type"], "p_phantom": f["p_phantom"].round(4),
            "p_misplaced": f["p_misplaced"].round(4), "p_delisted": f["p_delisted"].round(4),
            "days_without_sale": f["run"].astype(int), "system_on_hand": f["oh"].astype(int),
            "usual_daily_sales": f["rate_pre28"].round(3),
            "margin_at_risk_per_day_inr": f["margin_at_risk_per_day_inr"].astype(float), "window": f["window"]})
        _bulk(conn, m.ShelfFlag.__table__, out)
    res = {"loaded": True, "daily_rows": n_daily, "flag_rows": len(out), "seconds": round(time.time() - t0, 1)}
    log.info("Loaded the R1 bundle: %s", res)
    return res


def ensure_loaded() -> None:
    with SessionLocal() as db:
        if is_loaded(db):
            return
    load_bundle()


if __name__ == "__main__":
    import argparse
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="store_true", help="replace the reference data and lists already loaded")
    a = ap.parse_args()
    init_db()
    print(load_bundle(replace=a.replace))
