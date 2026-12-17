#!/usr/bin/env python3
"""No-look-ahead audit, the same way the jury does it.

    python FULL_CODE/detector/tools/asof_check.py --asof 2026-09-15

1. cuts the main table after --asof (an "as-of copy"),
2. rebuilds the lists from that copy alone,
3. compares them with submission/R1_predictions.csv for every day the copy can
   cover (d - 1 <= asof). Any difference would mean the full run used data the
   store did not have yet. Writes FULL_CODE/detector/artifacts/asof_audit.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from stocksentry import config, pipeline  # noqa: E402


def compare(full_csv: Path, asof_csv: Path, asof: str) -> dict:
    full = pd.read_csv(full_csv, dtype=str, keep_default_na=False)
    cut = pd.read_csv(asof_csv, dtype=str, keep_default_na=False)
    last_list_day = (pd.Timestamp(asof) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    full = full[full["date"] <= last_list_day]
    key = ["date", "store_id", "rank"]
    m = full.merge(cut, on=key, how="outer", suffixes=("_full", "_asof"), indicator=True)
    same_rows = (m["_merge"] == "both")
    cols = ["sku_id", "confidence", "reason", "predicted_type"]
    diff = {c: int((same_rows & (m[f"{c}_full"] != m[f"{c}_asof"])).sum()) for c in cols}
    return {
        "asof": asof,
        "list_days_compared": sorted(full["date"].unique().tolist()),
        "rows_in_submission": int(len(full)),
        "rows_rebuilt_from_asof_copy": int(len(cut)),
        "rows_only_in_one_side": int((~same_rows).sum()),
        "mismatches_by_column": diff,
        "identical": bool((~same_rows).sum() == 0 and all(v == 0 for v in diff.values())),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default="2026-09-15")
    ap.add_argument("--submission", default=str(config.SUBMISSION_DIR / "R1_predictions.csv"))
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        pipeline.run(asof=a.asof, out_dir=tmp, artifacts=False, dev_check=False, verbose=False)
        res = compare(Path(a.submission), Path(tmp) / "R1_predictions.csv", a.asof)
    config.ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    out = config.ARTIFACT_DIR / "asof_audit.json"
    prev = json.loads(out.read_text()) if out.exists() else {}
    prev[a.asof] = res
    out.write_text(json.dumps(prev, indent=1))
    print(json.dumps(res, indent=1))
    return 0 if res["identical"] else 1


if __name__ == "__main__":
    sys.exit(main())
