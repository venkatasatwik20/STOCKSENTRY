"""End-to-end: data/ -> features -> models -> daily "go check this shelf" lists.

    python FULL_CODE/detector/run_pipeline.py                 # full run (dev check + test submission)
    python FULL_CODE/detector/run_pipeline.py --asof 2026-09-15   # simulate an as-of copy of the main table

No-look-ahead contract: the list for day d is built from feature rows of day
d-1 (see features.py), and the models are trained only on dev-window labels of
the 13 dev stores with features that obey the same rule. Lists are produced for
every window day whose d-1 is present in the data, so a truncated table simply
yields fewer days.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, explain, model
from .features import FeatureEngine
from .panel import load_labels, load_panel

OUT_COLS = ["date", "store_id", "sku_id", "rank", "confidence", "reason", "predicted_type"]
KEEP_FOR_APP = 40   # candidates kept per store-day for the app (rotation, "next 20")


def _rank(frame: pd.DataFrame, score: np.ndarray) -> np.ndarray:
    """Rank within (list day, store); ties broken by series index so results are deterministic."""
    order = np.lexsort((frame["col"].to_numpy(), -score, frame["store"].to_numpy(), frame["t"].to_numpy()))
    ranks = np.empty(len(frame), np.int64)
    key = frame["t"].to_numpy()[order].astype(np.int64) * 1000 + pd.factorize(frame["store"].to_numpy()[order])[0]
    first = np.r_[True, key[1:] != key[:-1]]
    grp_start = np.maximum.accumulate(np.where(first, np.arange(len(order)), 0))
    ranks[order] = np.arange(len(order)) - grp_start + 1
    return ranks


def _lists(p, frame: pd.DataFrame, score: np.ndarray, tprob: np.ndarray, keep: int) -> pd.DataFrame:
    rk = _rank(frame, score)
    sel = rk <= keep
    f = frame[sel].copy()
    f["rank"] = rk[sel]
    f["confidence"] = np.round(np.clip(score[sel], 0, 1), 4)
    ptype = model.TYPE_NAMES[np.argmax(tprob[sel], axis=1)]
    f["predicted_type"] = ptype
    f["p_phantom"], f["p_misplaced"], f["p_delisted"] = tprob[sel, 0], tprob[sel, 1], tprob[sel, 2]
    f["reason"] = explain.reasons(f, ptype)
    f["store_id"] = p.store[f["col"].to_numpy()]
    f["sku_id"] = p.sku[f["col"].to_numpy()]
    return f.sort_values(["date", "store_id", "rank"]).reset_index(drop=True)


def _to_submission(lists: pd.DataFrame) -> pd.DataFrame:
    sub = lists[lists["rank"] <= config.K].copy()
    sub["date"] = sub["date"].dt.strftime("%Y-%m-%d")
    return sub[OUT_COLS]


def dev_frames(p, fe: FeatureEngine, Y: np.ndarray, days: pd.DatetimeIndex):
    """Candidate rows for the dev window with labels attached.

    Returns (dev, lab, dev_stores): every candidate row, the labelled rows of the 13 dev
    stores (the only rows a model is ever trained on), and the set of dev stores."""
    dev = fe.frame(days)
    dev["store"] = p.store[dev["col"].to_numpy()]
    in_data = dev["t"].to_numpy() < p.T
    dev["y"] = 0
    dev.loc[in_data, "y"] = Y[dev["t"].to_numpy()[in_data], dev["col"].to_numpy()[in_data]]
    dev_stores = set(p.stores.index[p.stores["label_split"] == "dev_labelled"])
    lab = dev[dev["store"].isin(dev_stores) & in_data].reset_index(drop=True)
    return dev, lab, dev_stores


def run(data_dir=None, asof=None, out_dir=None, artifacts=True, dev_check=True, verbose=True) -> dict:
    t0 = time.time()
    log = (lambda *a: print(f"[{time.time() - t0:6.1f}s]", *a, flush=True)) if verbose else (lambda *a: None)
    out_dir = Path(out_dir or config.SUBMISSION_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)

    p = load_panel(data_dir, asof=asof)
    log(f"panel: {p.N:,} store-SKU series x {p.T} days ({p.dates[0].date()} .. {p.dates[-1].date()})")
    fe = FeatureEngine(p)
    Y = load_labels(p, data_dir)
    dev_days = pd.date_range(*config.DEV_WINDOW)
    test_days = pd.date_range(*config.TEST_WINDOW)

    dev, lab, dev_stores = dev_frames(p, fe, Y, dev_days)
    feats = model.feature_columns(lab)
    log(f"training rows: {len(lab):,} ({int(np.isin(lab['y'], [1, 2]).sum()):,} positive) with {len(feats)} features")

    det = model.train_detector(lab, feats)
    typ = model.train_typer(lab, feats)
    log("models trained on all 13 dev stores")

    result: dict = {"n_features": len(feats), "data_last_day": str(p.dates[-1].date())}

    # ---------------------------------------------------------------- test
    test = fe.frame(test_days)
    if len(test):
        test["store"] = p.store[test["col"].to_numpy()]
        test_lists = _lists(p, test, det.predict(test[feats]), typ.predict(test[feats]), KEEP_FOR_APP)
        sub = _to_submission(test_lists)
    else:
        test_lists = pd.DataFrame()
        sub = pd.DataFrame(columns=OUT_COLS)
    sub.to_csv(out_dir / "R1_predictions.csv", index=False)
    log(f"test: {len(sub):,} rows for {sub['date'].nunique() if len(sub) else 0} days -> {out_dir / 'R1_predictions.csv'}")
    result["test_rows"] = int(len(sub))

    # ----------------------------------------------------------------- dev
    dev_lists = pd.DataFrame()
    if dev_check and len(lab):
        oof_s, oof_t = model.oof_predict(lab, feats)
        rest = dev[~dev["store"].isin(dev_stores)].reset_index(drop=True)
        parts = [_lists(p, lab, oof_s, oof_t, KEEP_FOR_APP)]
        if len(rest):
            parts.append(_lists(p, rest, det.predict(rest[feats]), typ.predict(rest[feats]), KEEP_FOR_APP))
        dev_lists = pd.concat(parts, ignore_index=True).sort_values(["date", "store_id", "rank"])
        _to_submission(dev_lists).to_csv(out_dir / "R1_predictions_dev.csv", index=False)
        log(f"dev (leave-stores-out for the 13 labelled stores) -> {out_dir / 'R1_predictions_dev.csv'}")

    if artifacts:
        art = config.ARTIFACT_DIR
        art.mkdir(parents=True, exist_ok=True)
        det.save_model(str(art / "detector.txt"))
        typ.save_model(str(art / "typer.txt"))
        imp = pd.Series(det.feature_importance("gain"), index=feats).sort_values(ascending=False)
        imp.round(1).to_json(art / "feature_importance.json", indent=1)
        keep_cols = ["date", "store_id", "sku_id", "rank", "confidence", "reason", "predicted_type",
                     "p_phantom", "p_misplaced", "p_delisted", "run", "oh", "rate_pre28", "days_since_deliv",
                     "last_deliv_size", "hist_max_run", "peer_share_long_run", "count_corr_units365"]
        allv = pd.concat([x for x in (dev_lists, test_lists) if len(x)], ignore_index=True)
        if len(allv):
            allv["window"] = np.where(allv["date"] >= pd.Timestamp(config.TEST_WINDOW[0]), "test", "dev")
            allv[keep_cols + ["window"]].to_parquet(art / "flag_candidates.parquet", index=False)
        log(f"artifacts -> {art}")
    result["seconds"] = round(time.time() - t0, 1)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description="StockSentry R1 pipeline")
    ap.add_argument("--data", default=None, help="folder with the pack's data files (default FULL_CODE/data)")
    ap.add_argument("--asof", default=None, help="cut the main table after this day (YYYY-MM-DD) to simulate an as-of copy")
    ap.add_argument("--out-dir", default=None, help="where to write the CSVs (default <project>/submission)")
    ap.add_argument("--no-dev", action="store_true", help="skip the leave-stores-out dev check (faster)")
    ap.add_argument("--no-artifacts", action="store_true", help="do not write models / app artifacts")
    a = ap.parse_args(argv)
    res = run(a.data, a.asof, a.out_dir, artifacts=not a.no_artifacts, dev_check=not a.no_dev)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
