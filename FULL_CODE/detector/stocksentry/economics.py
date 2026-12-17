"""Rupees recovered per year, with the arithmetic shown.

Method (dev window, 13 labelled stores, 91 days; lists are the honest
leave-stores-out lists, so this is what a new store would see):

1. For every positive episode (phantom or misplaced), the lost sales per day
   are the item's usual sales: mean units/day over the 28 days before the
   episode began, times unit price (revenue) or unit margin (gross margin).
2. The episode is "caught" on the first day it appears in that store's top-20
   list. We assume the manager checks it that morning and the fix works from
   the NEXT day (conservative: the flag day itself is not counted as saved).
3. Recovered = lost value on the episode days after the first flag.
4. Annualise: x 365 / 91 days, x 25 / 13 stores (the chain has 25 stores).

The same is computed for the official baseline's list, so the gain is shown
against a simple rule, not against doing nothing only.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import config


def _episode_values(data_dir: Path) -> pd.DataFrame:
    truth = pd.read_csv(data_dir / "dev_truth.csv", parse_dates=["date"])
    pos = truth[truth["label_type"].isin(config.POSITIVE_TYPES)]
    df = pd.read_parquet(data_dir / "daily_sales_inventory.parquet", columns=["date", "store_id", "sku_id", "units_sold"])
    df["store_id"] = df["store_id"].astype(str)
    df["sku_id"] = df["sku_id"].astype(str)
    lab = pd.read_csv(data_dir / "dev_labels.csv", parse_dates=["episode_start_date"])
    lab = lab[lab["episode_id"].isin(pos["episode_id"].unique())]
    # usual sales: 28 days before the episode began
    m = df.merge(lab[["episode_id", "store_id", "sku_id", "episode_start_date"]], on=["store_id", "sku_id"])
    m = m[(m["date"] < m["episode_start_date"]) & (m["date"] >= m["episode_start_date"] - pd.Timedelta(days=28))]
    rate = m.groupby("episode_id")["units_sold"].sum() / 28.0
    sku = pd.read_csv(data_dir / "sku_master.csv").set_index("sku_id")
    pos = pos.assign(rate=pos["episode_id"].map(rate).fillna(0.0).to_numpy())
    pos["price"] = sku["unit_price_inr"].reindex(pos["sku_id"]).to_numpy()
    pos["margin"] = sku["unit_margin_inr"].reindex(pos["sku_id"]).to_numpy()
    return pos


def _recovered(pos: pd.DataFrame, lists: pd.DataFrame) -> dict:
    lists = lists[lists["rank"] <= config.K][["date", "store_id", "sku_id"]].copy()
    lists["date"] = pd.to_datetime(lists["date"])
    hit = pos.merge(lists.assign(flag=1), on=["date", "store_id", "sku_id"], how="left")
    hit["flag"] = hit["flag"].fillna(0)
    first = hit[hit["flag"] == 1].groupby("episode_id")["date"].min()
    hit["first_flag"] = hit["episode_id"].map(first)
    saved = hit[hit["first_flag"].notna() & (hit["date"] > hit["first_flag"])]
    return {
        "episodes_caught": int(first.size),
        "shelf_days_saved": int(len(saved)),
        "units_saved": float((saved["rate"]).sum()),
        "revenue_saved_inr": float((saved["rate"] * saved["price"]).sum()),
        "margin_saved_inr": float((saved["rate"] * saved["margin"]).sum()),
    }


def impact(dev_lists_csv: Path, data_dir: Path | None = None, baseline_csv: Path | None = None) -> dict:
    data_dir = Path(data_dir or config.DATA_DIR)
    pos = _episode_values(data_dir)
    days = len(pd.date_range(*config.DEV_WINDOW))
    n_dev_stores = int(pos["store_id"].nunique())
    scale = 365.0 / days * 25.0 / n_dev_stores
    leak_rev = float((pos["rate"] * pos["price"]).sum())
    leak_mar = float((pos["rate"] * pos["margin"]).sum())
    ours = _recovered(pos, pd.read_csv(dev_lists_csv))
    out = {
        "window": f"{config.DEV_WINDOW[0]} .. {config.DEV_WINDOW[1]} ({days} days), {n_dev_stores} labelled stores",
        "annualisation_factor": round(scale, 4),
        "annualisation_arithmetic": f"365 / {days} days x 25 / {n_dev_stores} stores = {scale:.3f}",
        "leak": {
            "positive_shelf_days": int(len(pos)),
            "positive_episodes": int(pos["episode_id"].nunique()),
            "lost_revenue_in_window_inr": round(leak_rev),
            "lost_margin_in_window_inr": round(leak_mar),
            "lost_revenue_per_year_chain_inr": round(leak_rev * scale),
            "lost_margin_per_year_chain_inr": round(leak_mar * scale),
        },
        "stocksentry": {k: (round(v) if isinstance(v, float) else v) for k, v in ours.items()},
    }
    out["stocksentry"]["revenue_saved_per_year_chain_inr"] = round(ours["revenue_saved_inr"] * scale)
    out["stocksentry"]["margin_saved_per_year_chain_inr"] = round(ours["margin_saved_inr"] * scale)
    out["stocksentry"]["share_of_leak_recovered"] = round(ours["revenue_saved_inr"] / max(leak_rev, 1), 4)
    out["arithmetic"] = (
        f"Recovered margin per year = margin saved in window Rs {ours['margin_saved_inr']:,.0f} x {scale:.3f} "
        f"= Rs {ours['margin_saved_inr'] * scale:,.0f} (revenue: Rs {ours['revenue_saved_inr']:,.0f} x {scale:.3f} "
        f"= Rs {ours['revenue_saved_inr'] * scale:,.0f})")
    if baseline_csv is not None and Path(baseline_csv).exists():
        base = _recovered(pos, pd.read_csv(baseline_csv))
        out["baseline"] = {k: (round(v) if isinstance(v, float) else v) for k, v in base.items()}
        out["baseline"]["margin_saved_per_year_chain_inr"] = round(base["margin_saved_inr"] * scale)
        out["gain_vs_baseline_margin_per_year_inr"] = round((ours["margin_saved_inr"] - base["margin_saved_inr"]) * scale)
    out["assumptions"] = [
        "Lost sales per day on a wrong shelf = the item's average daily sales in the 28 days before the episode began.",
        "A flagged shelf is checked that morning and fixed from the next day; the flag day itself is not counted.",
        "Only the 800 tracked packaged SKUs are covered, so whole-store losses are larger.",
        "Margin is the pack's unit_margin_inr; no extra benefit is claimed for basket effects or customer loyalty.",
        "The dev window (Jun-Sep) is assumed representative of the year; festive months may be higher.",
    ]
    return out


def write(dev_lists_csv: Path, out_json: Path, data_dir=None, baseline_csv=None) -> dict:
    res = impact(dev_lists_csv, data_dir, baseline_csv)
    Path(out_json).write_text(json.dumps(res, indent=1))
    return res
