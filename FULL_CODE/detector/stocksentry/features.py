"""Causal feature engine.

Every feature in row t describes the shelf as the store knows it at the END of
day t, so it may be used for the list of day d = t + 1. Nothing here reads a
row later than t: windowed statistics use cumulative sums that stop at t, and
state features are updated by a single forward pass over the days. There are
no global (whole-table) normalisations. `tests/test_no_lookahead.py` checks
this by recomputing features on a truncated copy of the data.

Signal families (see README for the reasoning):
  A. demand surprise   - how unusual is the current zero-sales run for THIS item?
  B. stock behaviour   - frozen on-hand, deliveries with no sales after them,
                         where on-hand sits relative to the item's reorder point
  C. shrink memory     - past stock-count corrections (on-hand drops that sales
                         do not explain) for this shelf and this store
  D. peer comparison   - is the same SKU still selling in the other stores?
                         (a chain-wide stop is a delisting, not a wrong shelf)
  E. context           - store closures, promotions, calendar, product facts
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .panel import Panel

EPS = 1e-6


def _cum(x: np.ndarray) -> np.ndarray:
    """Cumulative sum with a leading zero row: sum of rows [a, b) = c[b] - c[a]."""
    c = np.zeros((x.shape[0] + 1,) + x.shape[1:], dtype=np.float64)
    np.cumsum(x, axis=0, dtype=np.float64, out=c[1:])
    return c


def _take(c: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """c[rows[j], j] for every column j."""
    return c[rows, np.arange(c.shape[1])]


class FeatureEngine:
    """Precomputes the (T, N) state needed to build feature rows for any day."""

    def __init__(self, p: Panel):
        self.p = p
        T, N = p.T, p.N
        s, oh = p.sales, p.onhand
        open_ = ~p.closed[:, p.store_idx]                     # (T, N) store open that day
        self.open = open_

        # ---------------------------------------------------------------- runs
        run_open = np.zeros((T, N), np.int32)                 # zero-sale days, closures skipped
        run_cal = np.zeros((T, N), np.int32)                  # calendar days since last sale
        oh_stuck = np.zeros((T, N), np.int32)                 # days on-hand unchanged
        r_o = np.zeros(N, np.int32)
        r_c = np.zeros(N, np.int32)
        st_ = np.zeros(N, np.int32)
        for t in range(T):
            zero = s[t] == 0
            r_c = np.where(zero, r_c + 1, 0)
            r_o = np.where(zero, np.where(open_[t], r_o + 1, r_o), 0)
            if t > 0:
                st_ = np.where(oh[t] == oh[t - 1], st_ + 1, 0)
            run_cal[t], run_open[t], oh_stuck[t] = r_c, r_o, st_
        self.run_open, self.run_cal, self.oh_stuck = run_open, run_cal, oh_stuck

        # ------------------------------------------------------- adjustments
        # adj_t = change in on-hand that sales do not explain.
        #   > 0  : a delivery (or an upward correction)
        #   < 0  : stock written off / corrected down at a count (shrink)
        adj = np.zeros((T, N), np.float32)
        adj[1:] = oh[1:] - oh[:-1] + s[1:]
        # a carried-forward (missing) reading says nothing about adjustments
        miss = p.onhand_missing
        adj[1:][miss[1:] | miss[:-1]] = 0.0
        adj[0] = 0.0
        case = p.skus["case_pack"].reindex(p.sku).to_numpy(dtype=np.float32)
        deliv = adj >= np.maximum(case, 1)[None, :] * 0.999   # replenishment comes in whole cases
        neg = adj <= -0.5
        self.adj, self.deliv, self.neg = adj, deliv, neg

        days_since_deliv = np.full((T, N), 999, np.int32)
        last_deliv_size = np.zeros((T, N), np.float32)
        rop = np.full((T, N), np.nan, np.float32)             # EWMA of on-hand just before a delivery
        cycle = np.full((T, N), np.nan, np.float32)           # EWMA of days between deliveries
        days_since_neg = np.full((T, N), 999, np.int32)
        d_dl = np.full(N, 999, np.int32)
        size = np.zeros(N, np.float32)
        r_ = np.full(N, np.nan, np.float32)
        cy = np.full(N, np.nan, np.float32)
        d_ng = np.full(N, 999, np.int32)
        a = 0.3
        for t in range(T):
            dv = deliv[t]
            if t > 0:
                pre = oh[t - 1]
                r_ = np.where(dv, np.where(np.isnan(r_), pre, (1 - a) * r_ + a * pre), r_)
                gap = (d_dl + 1).astype(np.float32)
                okgap = dv & (d_dl < 999)
                cy = np.where(okgap, np.where(np.isnan(cy), gap, (1 - a) * cy + a * gap), cy)
            d_dl = np.where(dv, 0, np.minimum(d_dl + 1, 999))
            size = np.where(dv, adj[t], size)
            d_ng = np.where(neg[t], 0, np.minimum(d_ng + 1, 999))
            days_since_deliv[t], last_deliv_size[t], rop[t], cycle[t], days_since_neg[t] = d_dl, size, r_, cy, d_ng
        self.days_since_deliv, self.last_deliv_size = days_since_deliv, last_deliv_size
        self.rop, self.cycle, self.days_since_neg = rop, cycle, days_since_neg

        # ------------------------------------------------ cumulative helpers
        self.cs = _cum(s)
        self.cz = _cum(((s == 0) & open_).astype(np.float32))
        self.co = _cum(open_.astype(np.float32))
        self.cpromo = _cum(p.promo.astype(np.float32))
        self.cneg_n = _cum(neg.astype(np.float32))
        self.cneg_u = _cum(np.where(neg, -adj, 0).astype(np.float32))
        self.cneg_count_day = _cum((neg & (p.dates.day.values <= 3)[:, None]).astype(np.float32))
        self.cdeliv = _cum(deliv.astype(np.float32))

        # ------------------------------------------------ monthly stock counts
        # Saffron counts stock at the start of each month; a count resets the
        # system figure to what was physically found. A store-day is a "count
        # day" when it falls on day 1-3 of the month and an unusual number of
        # its shelves were corrected (detected causally from that day's data).
        S = len(p.store_ids)
        neg_store = np.zeros((T, S), np.float64)
        for j in range(S):
            neg_store[:, j] = neg[:, p.store_idx == j].sum(axis=1)
        early = (p.dates.day.values <= 3)[:, None]
        count_day = early & (neg_store >= 0.01 * np.bincount(p.store_idx, minlength=S)[None, :])
        last_count = np.full((T, S), -1, np.int32)
        lc = np.full(S, -1, np.int32)
        for t in range(T):
            lc = np.where(count_day[t], t, lc)
            last_count[t] = lc
        self.count_day, self.last_count = count_day, last_count
        cd_series = count_day[:, p.store_idx]
        # what each count revealed for this shelf (units the system over-counted)
        self.ccount_u = _cum(np.where(cd_series & neg, -adj, 0).astype(np.float32))
        self.ccount_n = _cum((cd_series & neg).astype(np.float32))
        self.ccount_days = _cum(cd_series.astype(np.float32))

        # empirical survival of zero-sales runs: how often did a run of this
        # item, in this store, reach length r before? (one hit per run)
        self.surv_thr = np.array([1, 2, 3, 4, 5, 7, 10, 14, 21, 28], np.int32)
        self.creach = [_cum((run_open == r).astype(np.float32)) for r in self.surv_thr]

        # rolling max of the open-day zero run over 182 days (for "longest gap seen before")
        self.run_max182 = pd.DataFrame(run_open).rolling(182, min_periods=1).max().to_numpy(np.float32)

        # ------------------------------------------- store-level aggregates
        S = len(p.store_ids)
        def by_store(x):  # (T, N) -> (T, S) column sums
            out = np.zeros((x.shape[0], S), np.float64)
            for j in range(S):
                out[:, j] = x[:, p.store_idx == j].sum(axis=1)
            return out
        self.store_cs = _cum(by_store(s))
        self.store_cneg_u = _cum(by_store(np.where(neg, -adj, 0)))
        self.store_n = np.bincount(p.store_idx, minlength=S).astype(np.float64)

        # --------------------------------------------- SKU-level (peer) state
        self.sku_n = np.bincount(p.sku_idx, minlength=len(p.sku_ids)).astype(np.float64)

        # --------------------------------------------------- static product/store facts
        sk = p.skus.reindex(p.sku)
        sm = p.stores.reindex(p.store)
        allsk = p.skus
        self.static = pd.DataFrame({
            "price": sk["unit_price_inr"].to_numpy(np.float32),
            "margin": sk["unit_margin_inr"].to_numpy(np.float32),
            "case_pack": case,
            "category": pd.Series(sk["category"].to_numpy()).map(
                {c: i for i, c in enumerate(sorted(allsk["category"].unique()))}).to_numpy(np.int16),
            "shelf_life": pd.Series(sk["shelf_life_class"].to_numpy()).map(
                {c: i for i, c in enumerate(sorted(allsk["shelf_life_class"].unique()))}).to_numpy(np.int16),
            "format": pd.Series(sm["format"].to_numpy()).map({"Express": 0, "Market": 1, "Hyper": 2}).to_numpy(np.int16),
            "size_sqft": sm["size_sqft"].to_numpy(np.float32),
            "city_tier": sm["city_tier"].to_numpy(np.int16),
        })
        self.holiday_days = set(pd.to_datetime(p.holidays["date"]).dt.normalize())

    # ------------------------------------------------------------------ rows
    def rows(self, t: int) -> pd.DataFrame:
        """Feature rows for every series, as known at the end of day t
        (i.e. for the list of day t + 1)."""
        p = self.p
        N = p.N
        cols = np.arange(N)
        s, oh = p.sales, p.onhand
        run = self.run_open[t].astype(np.float32)
        runc = self.run_cal[t]
        start = t - runc + 1                         # first day of the zero run (t+1 if sold on t)
        start = np.clip(start, 0, t + 1)
        f = {}
        f["run"] = run
        f["run_cal"] = runc.astype(np.float32)

        # A. demand surprise ---------------------------------------------------
        def pre_rate(L, min_span):
            lo = np.clip(start - L, 0, None)
            span = (self.co[start, cols] - self.co[lo, cols])
            sales = self.cs[start, cols] - self.cs[lo, cols]
            zeros = self.cz[start, cols] - self.cz[lo, cols]
            rate = np.where(span >= min_span, sales / np.maximum(span, 1), np.nan)
            p0 = np.where(span >= min_span, zeros / np.maximum(span, 1), np.nan)
            nz = span - zeros
            size = np.where(nz > 0, sales / np.maximum(nz, 1), np.nan)
            return rate.astype(np.float32), p0.astype(np.float32), size.astype(np.float32)
        r28, p0_28, _ = pre_rate(28, 7)
        r91, p0_91, size91 = pre_rate(91, 14)
        f["rate_pre28"], f["rate_pre91"] = r28, r91
        f["p0_pre28"], f["p0_pre91"] = p0_28, p0_91
        f["sale_size91"] = size91
        f["exp_sales_run"] = r28 * run
        f["exp_sales_run91"] = r91 * run
        f["logp_zero_run"] = run * np.log(np.clip(p0_91, 1e-3, 0.999))
        f["logp_zero_run28"] = run * np.log(np.clip(p0_28, 1e-3, 0.999))
        hist_row = np.clip(start - 1, 0, None)
        hist_max = np.where(start - 1 >= 0, self.run_max182[hist_row, cols], np.nan)
        f["hist_max_run"] = hist_max.astype(np.float32)
        f["run_over_hist_max"] = (run / np.maximum(hist_max, 1)).astype(np.float32)
        # survival: share of past runs (365 days before this run began) that lasted >= current length
        lo_s = np.clip(start - 365, 0, None)
        n_runs = self.creach[0][start, cols] - self.creach[0][lo_s, cols]
        k = np.clip(np.searchsorted(self.surv_thr, run.astype(np.int32), side="right") - 1, 0, None)
        reach = np.zeros(N, np.float64)
        reach_next = np.zeros(N, np.float64)
        for i in range(len(self.surv_thr)):
            sel = k == i
            if sel.any():
                c = self.creach[i]
                reach[sel] = c[start[sel], cols[sel]] - c[lo_s[sel], cols[sel]]
                if i + 1 < len(self.surv_thr):
                    c2 = self.creach[i + 1]
                    reach_next[sel] = c2[start[sel], cols[sel]] - c2[lo_s[sel], cols[sel]]
        f["n_past_runs"] = n_runs.astype(np.float32)
        f["surv_run"] = np.where(run >= 1, (reach + 0.5) / (n_runs + 1), 1.0).astype(np.float32)
        f["surv_next"] = np.where(run >= 1, (reach_next + 0.5) / (n_runs + 1), 1.0).astype(np.float32)
        lo7, lo28 = max(t + 1 - 7, 0), max(t + 1 - 28, 0)
        f["sales_7"] = (self.cs[t + 1] - self.cs[lo7]).astype(np.float32)
        f["sales_28"] = (self.cs[t + 1] - self.cs[lo28]).astype(np.float32)
        f["sales_t"] = s[t]
        f["sales_t1"] = s[t - 1] if t >= 1 else np.zeros(N, np.float32)
        f["trend_7_28"] = (f["sales_7"] / 7) / (f["sales_28"] / 28 + EPS)
        f["promo_t"] = p.promo[t].astype(np.float32)
        f["promo_days_in_run"] = (self.cpromo[t + 1, cols] - self.cpromo[start, cols]).astype(np.float32)
        f["exp_sales_run_promo"] = r28 * (run + f["promo_days_in_run"])   # promo roughly doubles demand

        # B. stock behaviour ---------------------------------------------------
        f["oh"] = oh[t]
        f["oh_missing_t"] = p.onhand_missing[t].astype(np.float32)
        f["oh_cover_days"] = oh[t] / (r28 + 0.05)
        f["oh_stuck"] = self.oh_stuck[t].astype(np.float32)
        ls = np.clip(t - runc, 0, t)                  # last sale day (clipped)
        f["oh_at_last_sale"] = oh[ls, cols]
        f["oh_change_since_sale"] = oh[t] - oh[ls, cols]
        dsd = self.days_since_deliv[t].astype(np.float32)
        f["days_since_deliv"] = dsd
        f["last_deliv_size"] = self.last_deliv_size[t]
        f["deliv_in_run"] = (dsd < runc).astype(np.float32)       # stock arrived, no sale since
        dl_start = np.clip(t - self.days_since_deliv[t], 0, t + 1)
        f["sales_since_deliv"] = np.where(dsd < 999, self.cs[t + 1, cols] - self.cs[dl_start, cols], np.nan).astype(np.float32)
        f["deliv_count_91"] = (self.cdeliv[t + 1] - self.cdeliv[max(t + 1 - 91, 0)]).astype(np.float32)
        f["rop"] = self.rop[t]
        f["oh_minus_rop"] = oh[t] - self.rop[t]
        f["oh_over_rop"] = oh[t] / (self.rop[t] + 1)
        f["deliv_cycle"] = self.cycle[t]
        f["deliv_overdue"] = dsd / (self.cycle[t] + 1)
        f["adj_t"] = self.adj[t]

        # C. shrink memory ---------------------------------------------------
        lo365, lo91 = max(t + 1 - 365, 0), max(t + 1 - 91, 0)
        f["neg_adj_n365"] = (self.cneg_n[t + 1] - self.cneg_n[lo365]).astype(np.float32)
        f["neg_adj_n91"] = (self.cneg_n[t + 1] - self.cneg_n[lo91]).astype(np.float32)
        f["count_down_n365"] = (self.cneg_count_day[t + 1] - self.cneg_count_day[lo365]).astype(np.float32)
        negu = self.cneg_u[t + 1] - self.cneg_u[lo365]
        sal365 = self.cs[t + 1] - self.cs[lo365]
        f["shrink_ratio365"] = (negu / (sal365 + 1)).astype(np.float32)
        f["days_since_neg_adj"] = self.days_since_neg[t].astype(np.float32)
        lo182 = max(t + 1 - 182, 0)
        st_negu = self.store_cneg_u[t + 1] - self.store_cneg_u[lo182]
        st_sal = self.store_cs[t + 1] - self.store_cs[lo182]
        f["store_shrink_ratio182"] = (st_negu / (st_sal + 1))[p.store_idx].astype(np.float32)

        # the "invisible gap": units lost since the last count that the system
        # still believes are there. The shelf is empty once the gap >= on-hand.
        S = len(p.store_ids)
        lc = self.last_count[t][p.store_idx]
        has_lc = lc >= 0
        lcs = np.where(has_lc, lc, 0)
        days_since_count = np.where(has_lc, t - lc, np.nan).astype(np.float32)
        f["days_since_count"] = days_since_count
        n_counts = self.ccount_days[t + 1] - self.ccount_days[lo365]
        cu = self.ccount_u[t + 1] - self.ccount_u[lo365]
        cn = self.ccount_n[t + 1] - self.ccount_n[lo365]
        f["count_corr_units365"] = cu.astype(np.float32)
        f["count_corr_share365"] = (cn / np.maximum(n_counts, 1)).astype(np.float32)
        # monthly gap per count, shrunk towards the store-wide average (empirical Bayes)
        per_count = cu / np.maximum(n_counts, 1)
        st_sum = np.bincount(p.store_idx, weights=per_count, minlength=S) / self.store_n
        prior_w = 2.0
        gap_month = (cu + prior_w * st_sum[p.store_idx]) / (np.maximum(n_counts, 0) + prior_w)
        f["gap_per_month"] = gap_month.astype(np.float32)
        exp_gap = gap_month * np.nan_to_num(days_since_count, nan=15.0) / 30.4
        f["exp_gap_now"] = exp_gap.astype(np.float32)
        f["gap_over_oh"] = (exp_gap / (oh[t] + 0.5)).astype(np.float32)
        f["sales_since_count"] = np.where(has_lc, self.cs[t + 1, cols] - self.cs[np.clip(lcs + 1, 0, t + 1), cols],
                                          np.nan).astype(np.float32)
        f["oh_at_count"] = np.where(has_lc, oh[lcs, cols], np.nan).astype(np.float32)
        f["corrected_at_last_count"] = np.where(has_lc, self.neg[lcs, cols] & self.count_day[lcs, p.store_idx], False).astype(np.float32)
        f["zero_since_count"] = (has_lc & (runc >= t - lcs)).astype(np.float32)

        # D. peer comparison -------------------------------------------------
        M = len(p.sku_ids)
        long_run = (self.run_open[t] >= 7).astype(np.float64)
        sku_long = np.bincount(p.sku_idx, weights=long_run, minlength=M)
        f["peer_share_long_run"] = ((sku_long[p.sku_idx] - long_run) / np.maximum(self.sku_n[p.sku_idx] - 1, 1)).astype(np.float32)
        s7 = self.cs[t + 1] - self.cs[lo7]
        s35 = self.cs[max(t + 1 - 7, 0)] - self.cs[max(t + 1 - 35, 0)]
        sku7 = np.bincount(p.sku_idx, weights=s7, minlength=M)
        sku35 = np.bincount(p.sku_idx, weights=s35, minlength=M)
        f["peer_trend"] = (((sku7[p.sku_idx] - s7) / 7) / ((sku35[p.sku_idx] - s35) / 28 + 0.1)).astype(np.float32)
        run_mean = np.bincount(p.sku_idx, weights=self.run_open[t].astype(np.float64), minlength=M)
        f["peer_mean_run"] = ((run_mean[p.sku_idx] - self.run_open[t]) / np.maximum(self.sku_n[p.sku_idx] - 1, 1)).astype(np.float32)

        # E. context -----------------------------------------------------------
        S = len(p.store_ids)
        st_long = np.bincount(p.store_idx, weights=long_run, minlength=S) / self.store_n
        f["store_share_long_run"] = st_long[p.store_idx].astype(np.float32)
        st7 = self.store_cs[t + 1] - self.store_cs[lo7]
        st28 = self.store_cs[t + 1] - self.store_cs[lo28]
        f["store_trend"] = ((st7 / 7) / (st28 / 28 + 1))[p.store_idx].astype(np.float32)
        f["store_closed_t"] = p.closed[t][p.store_idx].astype(np.float32)
        d = p.dates[t] + pd.Timedelta(days=1)                 # the day the list is FOR (calendar only)
        f["dow"] = np.full(N, d.dayofweek, np.float32)
        f["dom"] = np.full(N, d.day, np.float32)
        f["holiday_next"] = np.full(N, float(d.normalize() in self.holiday_days), np.float32)
        out = pd.DataFrame(f)
        for c in self.static.columns:
            out[c] = self.static[c].to_numpy()
        return out

    def frame(self, list_days, mask_fn=None) -> pd.DataFrame:
        """Stack feature rows for each list day d (uses end of day d-1).
        Days whose d-1 is not in the data are skipped. Only candidate rows
        (system shows stock at the end of d-1) are kept."""
        p = self.p
        parts = []
        for d in pd.DatetimeIndex(list_days):
            t = p.t_of(d - pd.Timedelta(days=1))
            if t is None:
                continue
            f = self.rows(t)
            f["t"] = t + 1                                   # row index of the list day (may be == T)
            f["date"] = d.normalize()
            f["col"] = np.arange(p.N)
            keep = p.onhand[t] > 0
            if mask_fn is not None:
                keep &= mask_fn(p)
            parts.append(f[keep])
        if not parts:
            return pd.DataFrame()
        return pd.concat(parts, ignore_index=True)

