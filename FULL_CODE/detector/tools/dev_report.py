#!/usr/bin/env python3
"""Score the dev lists with the official scorer and write the reports the API serves.

    python FULL_CODE/detector/tools/dev_report.py

Writes FULL_CODE/detector/artifacts/metrics.json  (official evaluate.py numbers, ours vs baseline,
                                          per store format, day-to-day list behaviour)
       FULL_CODE/detector/artifacts/impact.json   (rupees recovered per year, arithmetic shown)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import evaluate  # noqa: E402  (the official scorer, unchanged)
from stocksentry import config, economics  # noqa: E402


def score(sub_csv: Path, truth_csv: Path) -> dict:
    truth = evaluate.load_truth(str(truth_csv))
    sub, _ = evaluate.load_submission(str(sub_csv))
    return evaluate.score(sub, truth)


def list_behaviour(sub_csv: Path) -> dict:
    s = pd.read_csv(sub_csv, parse_dates=["date"])
    s = s[s["rank"] <= config.K]
    prev = s.assign(date=s["date"] + pd.Timedelta(days=1))[["date", "store_id", "sku_id"]].assign(was=1)
    m = s.merge(prev, on=["date", "store_id", "sku_id"], how="left")
    m = m[m["date"] > m["date"].min()]
    repeat = float(m["was"].notna().mean())
    streak = s.groupby(["store_id", "sku_id"]).size()
    return {"share_of_list_also_on_yesterdays_list": round(repeat, 4),
            "new_candidates_per_store_day": round((1 - repeat) * config.K, 2),
            "median_days_listed_per_flagged_shelf": float(streak.median())}


def main():
    sub_dir = config.SUBMISSION_DIR
    truth = config.DATA_DIR / "dev_truth.csv"
    dev_csv = sub_dir / "R1_predictions_dev.csv"
    art = config.ARTIFACT_DIR
    art.mkdir(parents=True, exist_ok=True)
    base_dir = art / "baseline"
    subprocess.run([sys.executable, str(HERE / "baseline.py"), "--data", str(config.DATA_DIR),
                    "--out-dir", str(base_dir)], check=True, stdout=subprocess.DEVNULL)
    ours = score(dev_csv, truth)
    base = score(base_dir / "R1_predictions_dev.csv", truth)
    stores = pd.read_csv(config.DATA_DIR / "store_master.csv").set_index("store_id")
    by_fmt = (pd.Series(ours["precision_at_20_by_store"]).groupby(stores["format"]).mean().round(4).to_dict())
    keys = ["primary_score", "ceiling_precision_at_20", "row_recall", "episode_recall",
            "share_of_flags_on_delisted_decoys", "type_accuracy", "type_accuracy_by_true_type"]
    metrics = {
        "note": "Dev lists for the 13 labelled stores come from leave-stores-out models (each store scored by a "
                "model that never saw it), scored with the official evaluate.py.",
        "dev": {k: ours.get(k) for k in keys},
        "baseline_dev": {k: base.get(k) for k in keys if k in base},
        "lift_vs_baseline": round(ours["primary_score"] / base["primary_score"] - 1, 4),
        "precision_at_20_by_format": by_fmt,
        "precision_at_20_by_store": ours["precision_at_20_by_store"],
        "list_behaviour": list_behaviour(dev_csv),
    }
    (art / "metrics.json").write_text(json.dumps(metrics, indent=1))
    imp = economics.write(dev_csv, art / "impact.json", config.DATA_DIR, base_dir / "R1_predictions_dev.csv")
    print(json.dumps({"dev": metrics["dev"]["primary_score"], "baseline": metrics["baseline_dev"]["primary_score"],
                      "by_format": by_fmt, "list_behaviour": metrics["list_behaviour"],
                      "impact": imp["arithmetic"]}, indent=1))


if __name__ == "__main__":
    main()
