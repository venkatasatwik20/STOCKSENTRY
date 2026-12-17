"""Learned ranker on top of the causal features.

Two small gradient-boosted tree models (LightGBM):
* `detector`  : P(shelf is really wrong today | what the store knew last night),
                trained on dev-store labels, positives = phantom + misplaced.
* `typer`     : among wrong-looking shelves, which kind is it
                (phantom / misplaced / delisted)? Used for predicted_type.

Shallow trees (7 leaves) and a modest number of rounds: in leave-stores-out
validation deeper or longer-trained models scored worse on unseen stores,
i.e. they learned store quirks instead of shelf behaviour.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

NON_FEATURES = {"t", "date", "col", "y", "store"}

DETECTOR_PARAMS = dict(
    objective="binary", learning_rate=0.03, num_leaves=7, min_data_in_leaf=100,
    feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0,
    seed=config.SEED, num_threads=4, deterministic=True, force_col_wise=True, verbose=-1,
)
DETECTOR_ROUNDS = 1200

TYPER_PARAMS = dict(
    objective="multiclass", num_class=3, learning_rate=0.05, num_leaves=7, min_data_in_leaf=50,
    feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0,
    seed=config.SEED, num_threads=4, deterministic=True, force_col_wise=True, verbose=-1,
)
TYPER_ROUNDS = 300
TYPE_NAMES = np.array(["phantom", "misplaced", "delisted"])


def feature_columns(frame: pd.DataFrame) -> list[str]:
    return [c for c in frame.columns if c not in NON_FEATURES]


def train_detector(frame: pd.DataFrame, feats: list[str]):
    import lightgbm as lgb
    y = np.isin(frame["y"].to_numpy(), [1, 2]).astype(int)
    return lgb.train(DETECTOR_PARAMS, lgb.Dataset(frame[feats], y), num_boost_round=DETECTOR_ROUNDS)


def train_typer(frame: pd.DataFrame, feats: list[str]):
    import lightgbm as lgb
    lab = frame[frame["y"] > 0]
    return lgb.train(TYPER_PARAMS, lgb.Dataset(lab[feats], lab["y"].to_numpy() - 1), num_boost_round=TYPER_ROUNDS)


def store_folds(stores: np.ndarray, k: int = 5) -> list[np.ndarray]:
    return np.array_split(np.array(sorted(set(stores))), k)


def oof_predict(frame: pd.DataFrame, feats: list[str], k: int = 5):
    """Leave-stores-out predictions for the labelled frame: every row is scored
    by models that never saw its store. This is the honest dev estimate,
    because the leaderboard stores are also unseen."""
    score = np.zeros(len(frame))
    tprob = np.zeros((len(frame), 3))
    for fold in store_folds(frame["store"].to_numpy(), k):
        te = frame["store"].isin(fold).to_numpy()
        det = train_detector(frame[~te], feats)
        typ = train_typer(frame[~te], feats)
        score[te] = det.predict(frame.loc[te, feats])
        tprob[te] = typ.predict(frame.loc[te, feats])
    return score, tprob
