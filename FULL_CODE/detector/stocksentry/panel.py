"""Load the pack's files into a dense (day x store-SKU) panel.

The main table is a full panel (every carried SKU on every day), so a dense
float32 matrix of shape (T days, N store-SKU series) is both the fastest and the
simplest representation: 548 x 14,544 = 8M cells, about 32 MB per matrix.

Data cleaning done here (all causal, i.e. day t only ever uses days <= t):
* missing on_hand_eod (single cells or whole-store feed failures) are carried
  forward from the last known value; a flag matrix remembers where that happened;
* store-closure days (a store sells nothing at all) are flagged so that the
  feature code can skip them when counting "days without a sale".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import config


@dataclass
class Panel:
    dates: pd.DatetimeIndex          # (T,)
    sales: np.ndarray                # (T, N) float32 units sold
    onhand_raw: np.ndarray           # (T, N) float32, NaN where missing
    onhand: np.ndarray               # (T, N) float32, last value carried forward
    onhand_missing: np.ndarray       # (T, N) bool
    promo: np.ndarray                # (T, N) int8
    store: np.ndarray                # (N,) store_id per series
    sku: np.ndarray                  # (N,) sku_id per series
    store_idx: np.ndarray            # (N,) int index into store_ids
    sku_idx: np.ndarray              # (N,) int index into sku_ids
    store_ids: np.ndarray            # (S,)
    sku_ids: np.ndarray              # (M,)
    closed: np.ndarray               # (T, S) bool: store sold nothing that day
    stores: pd.DataFrame = field(repr=False)   # store_master indexed by store_id
    skus: pd.DataFrame = field(repr=False)     # sku_master indexed by sku_id
    holidays: pd.DataFrame = field(repr=False)

    @property
    def T(self) -> int:
        return len(self.dates)

    @property
    def N(self) -> int:
        return len(self.store)

    def t_of(self, day) -> int | None:
        """Row index of a calendar day, or None if that day is not in the data."""
        ts = np.datetime64(pd.Timestamp(day).normalize(), "ns")
        i = int(np.searchsorted(self.dates.values, ts))
        if i < self.T and self.dates.values[i] == ts:
            return i
        return None


def _codes(col: pd.Series):
    if isinstance(col.dtype, pd.CategoricalDtype):
        return col.cat.codes.to_numpy(), np.asarray(col.cat.categories, dtype=str)
    codes, uniq = pd.factorize(col, sort=True)
    return codes, np.asarray(uniq, dtype=str)


def load_panel(data_dir: Path | str | None = None, asof: str | None = None) -> Panel:
    """Load the panel. `asof` (YYYY-MM-DD) drops every row after that day,
    which simulates the organisers' "as-of copy" of the main table."""
    data_dir = Path(data_dir or config.DATA_DIR)
    df = pd.read_parquet(data_dir / "daily_sales_inventory.parquet",
                         columns=["date", "store_id", "sku_id", "units_sold", "on_hand_eod", "on_promo"])
    if asof is not None:
        df = df[df["date"] <= pd.Timestamp(asof)]
    dates = np.sort(df["date"].unique())
    t = np.searchsorted(dates, df["date"].to_numpy())
    st_c, st_u = _codes(df["store_id"])
    sk_c, sk_u = _codes(df["sku_id"])
    pair = st_c.astype(np.int64) * len(sk_u) + sk_c
    codes, uniq = pd.factorize(pair, sort=True)
    T, N = len(dates), len(uniq)

    sales = np.zeros((T, N), dtype=np.float32)
    onhand_raw = np.full((T, N), np.nan, dtype=np.float32)
    promo = np.zeros((T, N), dtype=np.int8)
    sales[t, codes] = df["units_sold"].to_numpy(dtype=np.float32)
    onhand_raw[t, codes] = df["on_hand_eod"].to_numpy(dtype=np.float32, na_value=np.nan)
    promo[t, codes] = df["on_promo"].to_numpy(dtype=np.int8)
    del df, t, pair, codes

    missing = np.isnan(onhand_raw)
    onhand = pd.DataFrame(onhand_raw).ffill().fillna(0.0).to_numpy(dtype=np.float32)

    store_idx_all = (uniq // len(sk_u)).astype(np.int64)
    sku_idx_all = (uniq % len(sk_u)).astype(np.int64)
    store = st_u[store_idx_all]
    sku = sk_u[sku_idx_all]
    store_ids, store_idx = np.unique(store, return_inverse=True)
    sku_ids, sku_idx = np.unique(sku, return_inverse=True)

    # store closed = the whole store sold nothing that day
    store_sales = np.zeros((T, len(store_ids)), dtype=np.float64)
    for j in range(len(store_ids)):
        store_sales[:, j] = sales[:, store_idx == j].sum(axis=1)
    closed = store_sales == 0

    stores = pd.read_csv(data_dir / "store_master.csv").set_index("store_id")
    skus = pd.read_csv(data_dir / "sku_master.csv").set_index("sku_id")
    holidays = pd.read_csv(data_dir / "holiday_calendar.csv", parse_dates=["date"])
    return Panel(pd.DatetimeIndex(dates), sales, onhand_raw, onhand, missing, promo, store, sku,
                 store_idx, sku_idx, store_ids, sku_ids, closed, stores, skus, holidays)


def load_labels(panel: Panel, data_dir: Path | str | None = None) -> np.ndarray:
    """(T, N) int8 label matrix from dev_truth.csv: 0 = negative/unlabelled,
    1 phantom, 2 misplaced, 3 delisted. Only dev-window days are filled."""
    data_dir = Path(data_dir or config.DATA_DIR)
    truth = pd.read_csv(data_dir / "dev_truth.csv", parse_dates=["date"])
    key = pd.Series(np.arange(panel.N), index=pd.MultiIndex.from_arrays([panel.store, panel.sku]))
    Y = np.zeros((panel.T, panel.N), dtype=np.int8)
    col = key.reindex(pd.MultiIndex.from_arrays([truth["store_id"], truth["sku_id"]])).to_numpy()
    row = np.searchsorted(panel.dates.values, truth["date"].values.astype("datetime64[ns]"))
    ok = ~np.isnan(col) & (row < panel.T)
    ok[ok] &= panel.dates.values[row[ok]] == truth["date"].values[ok].astype("datetime64[ns]")
    Y[row[ok], col[ok].astype(np.int64)] = truth["label_type"].map(config.LABEL_CODES).to_numpy()[ok]
    return Y
