#!/usr/bin/env python3
"""Build the R1 serving bundle the web backend loads (small enough for a free host).

    python FULL_CODE/detector/tools/build_bundle.py

Reads the pack's data files and the detector's artifacts, writes FULL_CODE/backend/r1_bundle/:
    stores.csv, skus.csv                 the pack's masters
    daily_inventory.parquet             every store x SKU from HISTORY_START to the last day
                                        (enough history for a 90-day chart of any dev or test day)
    dev_labels.parquet                  public dev labels (shown on dev-store charts only)
    flags.parquet                       the detector's ranked lists (ranks 1-40) with reasons and types
    reports/*.json                      dev score, rupee impact, as-of audit, feature importance
The bundle is derived from the synthetic pack only. It holds no hidden labels.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from stocksentry import __version__, config  # noqa: E402

HISTORY_START = "2026-03-01"
OUT = config.FULL_CODE / "backend" / "r1_bundle"


def main():
    data, art = config.DATA_DIR, config.ARTIFACT_DIR
    flags_path = art / "flag_candidates.parquet"
    if not flags_path.exists():
        sys.exit("Run FULL_CODE/detector/run_pipeline.py first (no flag_candidates.parquet).")
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "reports").mkdir(parents=True)
    shutil.copy(data / "store_master.csv", OUT / "stores.csv")
    shutil.copy(data / "sku_master.csv", OUT / "skus.csv")

    df = pd.read_parquet(data / "daily_sales_inventory.parquet")
    df = df[df["date"] >= pd.Timestamp(HISTORY_START)].copy()
    for c in ("store_id", "sku_id"):
        df[c] = df[c].astype(str)
    df = df.sort_values(["store_id", "sku_id", "date"], kind="stable")
    # small row groups so the backend can stream the file in a few MB of memory
    df.to_parquet(OUT / "daily_inventory.parquet", index=False, compression="zstd", row_group_size=50_000)

    truth = pd.read_csv(data / "dev_truth.csv", parse_dates=["date"])
    truth.to_parquet(OUT / "dev_labels.parquet", index=False, compression="zstd")

    f = pd.read_parquet(flags_path)
    sku = pd.read_csv(data / "sku_master.csv").set_index("sku_id")
    f["margin_at_risk_per_day_inr"] = (f["rate_pre28"].fillna(0).to_numpy()
                                       * sku["unit_margin_inr"].reindex(f["sku_id"]).to_numpy()).round(2)
    f.to_parquet(OUT / "flags.parquet", index=False, compression="zstd")

    for name in ("metrics.json", "impact.json", "asof_audit.json", "feature_importance.json", "ml_validation.json"):
        if (art / name).exists():
            shutil.copy(art / name, OUT / "reports" / name)
    manifest = {"model_version": f"stocksentry-{__version__}", "history_start": HISTORY_START,
                "data_last_day": str(df["date"].max().date()), "daily_rows": int(len(df)),
                "flag_rows": int(len(f))}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) / 1e6
    print(json.dumps(manifest | {"bundle_mb": round(size, 1), "path": str(OUT)}, indent=1))


if __name__ == "__main__":
    main()
