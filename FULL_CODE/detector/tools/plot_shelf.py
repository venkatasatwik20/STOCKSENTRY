#!/usr/bin/env python3
"""Sales-vs-stock chart for one flagged shelf (a stand-in until the app's screen exists).

    python FULL_CODE/detector/tools/plot_shelf.py --store STR-0XRP --date 2026-09-10 --rank 1
    python FULL_CODE/detector/tools/plot_shelf.py --store STR-BFPW --sku SKU-CT6HJD --date 2026-08-10

Reads the pack data directly (no database needed) and the submitted / dev lists.
The chart stops at d-1: it shows exactly what the model knew when it made the list.
"""
from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from stocksentry import config  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    ap.add_argument("--date", required=True, help="list day d")
    ap.add_argument("--sku")
    ap.add_argument("--rank", type=int, default=1)
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    d = pd.Timestamp(a.date)
    lists = pd.concat([pd.read_csv(config.SUBMISSION_DIR / f) for f in ("R1_predictions.csv", "R1_predictions_dev.csv")
                       if (config.SUBMISSION_DIR / f).exists()])
    day = lists[(lists["store_id"] == a.store) & (lists["date"] == d.strftime("%Y-%m-%d"))]
    row = day[day["sku_id"] == a.sku] if a.sku else day[day["rank"] == a.rank]
    sku = a.sku or row["sku_id"].iloc[0]
    df = pd.read_parquet(config.DATA_DIR / "daily_sales_inventory.parquet",
                         filters=[("store_id", "==", a.store), ("sku_id", "==", sku)])
    df = df[(df["date"] < d) & (df["date"] >= d - pd.Timedelta(days=a.days))]
    name = pd.read_csv(config.DATA_DIR / "sku_master.csv").set_index("sku_id").loc[sku, "sku_name"]

    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.bar(df["date"], df["units_sold"], color="#2a6f97", width=0.8, label="units sold (POS)")
    ax.set_ylabel("units sold per day")
    ax2 = ax.twinx()
    ax2.step(df["date"], df["on_hand_eod"].astype(float), where="post", color="#d1495b", lw=2,
             label="system on-hand (end of day)")
    ax2.set_ylabel("system on-hand")
    ax2.set_ylim(bottom=0)
    promo = df[df["on_promo"] == 1]
    if len(promo):
        ax.scatter(promo["date"], [0] * len(promo), marker="|", color="#edae49", s=80, label="on promotion")
    ax.axvline(d - pd.Timedelta(hours=12), color="grey", ls="--", lw=1)
    title = f"{a.store} · {name} ({sku}) · list for {d.date()}"
    if len(row):
        r = row.iloc[0]
        title += f" · rank {int(r['rank'])}, confidence {r['confidence']:.2f}"
        fig.text(0.01, 0.01, textwrap.fill(f"Reason: {r['reason']}", 150), fontsize=9)
    ax.set_title(title, fontsize=10)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    out = a.out or str(config.ARTIFACT_DIR / f"chart_{a.store}_{sku}_{d.date()}.png")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=130)
    print(out)


if __name__ == "__main__":
    main()
