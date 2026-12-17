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


def test_features_never_read_the_label_files(full, tmp_path):
    """Labels only enter through load_labels(). The panel and features are identical
    when dev_truth.csv and dev_labels.csv are not there at all."""
    for f in config.DATA_DIR.iterdir():
        if f.name not in ("dev_truth.csv", "dev_labels.csv"):
            (tmp_path / f.name).symlink_to(f)
    blind = FeatureEngine(load_panel(tmp_path))
    t = full.p.t_of("2026-09-10")
    a, b = full.rows(t), blind.rows(t)
    for c in a.columns:
        np.testing.assert_array_equal(a[c].to_numpy(), b[c].to_numpy(), err_msg=c)


def test_test_stores_never_train():
    """Training rows come only from the 13 dev stores, and the 12 test stores have no labels."""
    stores = pd.read_csv(config.DATA_DIR / "store_master.csv")
    truth = pd.read_csv(config.DATA_DIR / "dev_truth.csv")
    dev = set(stores.loc[stores["label_split"] == "dev_labelled", "store_id"])
    assert len(dev) == 13 and len(stores) - len(dev) == 12
    assert set(truth["store_id"]) <= dev
