"""Plain-English one-line reasons for each flag, built from the same causal
features the model used, so every reason is checkable against the chart."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _n(x: float) -> str:
    return f"{int(round(x))}"


def _unit(n: float, word: str) -> str:
    n = int(round(n))
    return f"{n} {word}" + ("" if n == 1 else "s")


def reason(r: pd.Series | dict, ptype: str = "") -> str:
    run = float(r["run"])
    oh = float(r["oh"])
    rate = r["rate_pre28"]
    rate = float(rate) if rate == rate else float(r["rate_pre91"]) if r["rate_pre91"] == r["rate_pre91"] else float("nan")
    parts: list[str] = []

    deliv_recent = r["deliv_in_run"] >= 1 and r["days_since_deliv"] < 60
    if run >= 1:
        parts.append(f"No sales for {_unit(run, 'day')} while system shows {_unit(oh, 'unit')}")
    else:
        parts.append(f"Sales stalled: system shows {_unit(oh, 'unit')} left")
    if rate == rate and rate > 0:
        parts.append(f"usually sells about {rate:.1f} per day")

    extra: list[str] = []
    if deliv_recent:
        extra.append(f"a {_n(r['last_deliv_size'])}-unit delivery {_unit(r['days_since_deliv'], 'day')} ago has not sold at all")
    hist = r["hist_max_run"]
    if run >= 3 and hist == hist and run > hist:
        extra.append(f"longest earlier gap in 6 months was {_unit(hist, 'day')}")
    if r["promo_days_in_run"] >= 1 and run >= 2:
        extra.append("no sales even on promotion")
    if r["count_corr_units365"] >= 1 and r["count_corr_share365"] > 0:
        extra.append("stock counts found units missing on this shelf before")
    if run >= 3 and r["peer_share_long_run"] < 0.15:
        extra.append("still selling in other stores")
    parts.extend(extra[:2])

    tail = {"misplaced": "check backroom and nearby aisles",
            "delisted": "possibly discontinued, confirm before recounting"}.get(ptype)
    if tail:
        parts.append(tail)
    s = "; ".join(parts)
    return s[0].upper() + s[1:]


def reasons(frame: pd.DataFrame, ptypes) -> list[str]:
    cols = ["run", "oh", "rate_pre28", "rate_pre91", "deliv_in_run", "days_since_deliv", "last_deliv_size",
            "hist_max_run", "promo_days_in_run", "count_corr_units365", "count_corr_share365", "peer_share_long_run"]
    recs = frame[cols].to_dict("records")
    return [reason(r, t) for r, t in zip(recs, np.asarray(ptypes, dtype=object))]
