"""Features for day t must not change when every row after t is deleted."""
import numpy as np
import pandas as pd
import pytest

from stocksentry import config
from stocksentry.features import FeatureEngine
from stocksentry.panel import load_panel

pytestmark = pytest.mark.skipif(not (config.DATA_DIR / "daily_sales_inventory.parquet").exists(),
                                reason="pack data not in FULL_CODE/data")


@pytest.fixture(scope="module")
def full():
    return FeatureEngine(load_panel())


@pytest.mark.parametrize("cut", ["2026-06-20", "2026-09-01", "2026-09-17"])
def test_features_identical_on_truncated_copy(full, cut):
    short = FeatureEngine(load_panel(asof=cut))
    t = short.p.T - 1                       # last day of the truncated copy
    assert short.p.dates[t] == pd.Timestamp(cut)
    a, b = full.rows(t), short.rows(t)
    assert list(a.columns) == list(b.columns)
    for c in a.columns:
        np.testing.assert_array_equal(a[c].to_numpy(), b[c].to_numpy(), err_msg=c)


def test_list_day_uses_previous_day(full):
    fr = full.frame(pd.date_range("2026-09-03", "2026-09-03"))
    t_prev = full.p.t_of("2026-09-02")
    assert (fr["t"] == t_prev + 1).all()
    # candidates are exactly the shelves where the system showed stock on d-1
    assert len(fr) == int((full.p.onhand[t_prev] > 0).sum())
