#!/usr/bin/env python3
"""Independent checks of the detector, written to artifacts/ml_validation.json.

    python FULL_CODE/detector/tools/validate_ml.py            # about 5 minutes on 4 cores

1. Folds        every dev store is held out exactly once; no store is in two folds.
2. Score        official evaluate.py on the leave-stores-out dev lists, against the README baseline.
3. Time + store a stricter check than the dev score: train on the OTHER stores' labels up to
                CUT only, then score the held-out stores on the days AFTER the cut. Nothing the
                model saw is later in time or from the same store. If this is close to the normal
                leave-stores-out score on the same days, the dev score is not inflated by
                cross-store information from the future.
4. Types        confusion matrix of predicted_type on flagged rows that have a true label.
5. Inputs       no feature column is named after a label, and the feature engine never reads
                the label files (also covered by tests/test_no_lookahead.py).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import evaluate  # noqa: E402  (the official scorer, unchanged)
from stocksentry import config, model  # noqa: E402
from stocksentry.features import FeatureEngine  # noqa: E402
from stocksentry.panel import load_labels, load_panel  # noqa: E402
from stocksentry.pipeline import _lists, _to_submission, dev_frames  # noqa: E402

CUT = pd.Timestamp("2026-08-03")   # train on list days <= CUT, score list days > CUT (30 days)
LABEL_WORDS = ("label", "truth", "episode", "phantom", "misplaced", "delisted", "y")


def _score(lists: pd.DataFrame, truth: pd.DataFrame, days=None) -> dict:
    sub = _to_submission(lists)
    t = truth
    if days is not None:
        keep = {d.strftime("%Y-%m-%d") for d in days}
        sub = sub[sub["date"].isin(keep)]
        t = truth[truth["date"].isin(keep)]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "s.csv"
        sub.to_csv(path, index=False)
        s, _ = evaluate.load_submission(str(path))
    t = t[t["store_id"].isin(lists["store_id"].unique())]
    r = evaluate.score(s, t)
    keys = ("primary_score", "ceiling_precision_at_20", "row_recall", "episode_recall",
            "share_of_flags_on_delisted_decoys", "type_accuracy", "n_store_days_scored")
    return {k: r.get(k) for k in keys}


def main() -> None:
    p = load_panel()
    fe = FeatureEngine(p)
    Y = load_labels(p)
    _, lab, dev_stores = dev_frames(p, fe, Y, pd.date_range(*config.DEV_WINDOW))
    feats = model.feature_columns(lab)
    truth = evaluate.load_truth(str(config.DATA_DIR / "dev_truth.csv"))
    truth = truth[truth["store_id"].isin(dev_stores)]
    out: dict = {"n_features": len(feats), "n_training_rows": int(len(lab)),
                 "n_dev_stores": len(dev_stores)}

    # 1. folds
    folds = model.store_folds(lab["store"].to_numpy())
    flat = [s for f in folds for s in f]
    out["folds"] = {"sizes": [len(f) for f in folds], "disjoint": len(flat) == len(set(flat)),
                    "cover_all_dev_stores": set(flat) == dev_stores}
    assert out["folds"]["disjoint"] and out["folds"]["cover_all_dev_stores"]

    # 2. normal leave-stores-out score (same as the pipeline's dev lists)
    oof_s, oof_t = model.oof_predict(lab, feats)
    oof_lists = _lists(p, lab, oof_s, oof_t, config.K)
    out["leave_stores_out"] = _score(oof_lists, truth)

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(HERE / "baseline.py"), "--data", str(config.DATA_DIR),
                        "--out-dir", tmp], check=True, capture_output=True)
        base_csv = next(Path(tmp).glob("*dev*.csv"), None) or next(Path(tmp).glob("*.csv"))
        bs, _ = evaluate.load_submission(str(base_csv))
        out["baseline"] = {k: v for k, v in evaluate.score(bs, truth).items()
                           if k in ("primary_score", "row_recall", "share_of_flags_on_delisted_decoys")}
    out["lift_vs_baseline"] = round(out["leave_stores_out"]["primary_score"] / out["baseline"]["primary_score"] - 1, 4)

    # 3. time + store forward check
    after = lab["date"] > CUT
    fwd_s, fwd_t = np.zeros(len(lab)), np.zeros((len(lab), 3))
    for fold in folds:
        held = lab["store"].isin(fold).to_numpy()
        train = lab[~held & ~after.to_numpy()]
        det, typ = model.train_detector(train, feats), model.train_typer(train, feats)
        te = held & after.to_numpy()
        fwd_s[te] = det.predict(lab.loc[te, feats])
        fwd_t[te] = typ.predict(lab.loc[te, feats])
    late = lab[after].reset_index(drop=True)
    days = pd.date_range(CUT + pd.Timedelta(days=1), config.DEV_WINDOW[1])
    out["time_and_store_forward"] = {
        "train_list_days": f"{config.DEV_WINDOW[0]} .. {CUT.date()} (other stores only)",
        "score_list_days": f"{days[0].date()} .. {days[-1].date()} (held-out stores)",
        "forward": _score(_lists(p, late, fwd_s[after.to_numpy()], fwd_t[after.to_numpy()], config.K), truth, days),
        "leave_stores_out_same_days": _score(_lists(p, late, oof_s[after.to_numpy()], oof_t[after.to_numpy()],
                                                    config.K), truth, days),
    }

    # 4. type confusion on flagged rows with a true label
    top = oof_lists.merge(truth.assign(date=pd.to_datetime(truth["date"]))[["date", "store_id", "sku_id", "label_type"]],
                          on=["date", "store_id", "sku_id"], how="inner")
    cm = pd.crosstab(top["label_type"], top["predicted_type"])
    out["type_confusion_on_flagged_rows"] = {"rows_true_cols_predicted": cm.to_dict(orient="index"),
                                             "accuracy": round(float((top["label_type"] == top["predicted_type"]).mean()), 4),
                                             "n": int(len(top))}

    # 5. inputs
    bad = [c for c in feats if c.lower() in LABEL_WORDS or any(w in c.lower() for w in LABEL_WORDS[:3])]
    out["feature_names_mentioning_labels"] = bad
    assert not bad, bad

    path = config.ARTIFACT_DIR / "ml_validation.json"
    path.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
