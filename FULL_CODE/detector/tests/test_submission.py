"""The submitted file follows every format rule of the README checklist."""
import pandas as pd
import pytest

from stocksentry import config

SUB = config.SUBMISSION_DIR / "R1_predictions.csv"
pytestmark = pytest.mark.skipif(not SUB.exists(), reason="run run_pipeline.py first")


DATA = config.DATA_DIR / "daily_sales_inventory.parquet"


@pytest.fixture(scope="module")
def sub():
    return pd.read_csv(SUB, dtype={"predicted_type": str}, keep_default_na=False)


def test_columns(sub):
    assert list(sub.columns) == ["date", "store_id", "sku_id", "rank", "confidence", "reason", "predicted_type"]


def test_every_date_and_store(sub):
    if not (config.DATA_DIR / "store_master.csv").exists():
        pytest.skip("pack data not in FULL_CODE/data")
    stores = pd.read_csv(config.DATA_DIR / "store_master.csv")["store_id"]
    want = {(d.strftime("%Y-%m-%d"), s) for d in pd.date_range(*config.TEST_WINDOW) for s in stores}
    assert set(zip(sub["date"], sub["store_id"])) == want


def test_budget_ranks_and_duplicates(sub):
    g = sub.groupby(["date", "store_id"])
    assert g.size().max() <= 20
    assert not sub.duplicated(["date", "store_id", "sku_id"]).any()
    assert not sub.duplicated(["date", "store_id", "rank"]).any()
    assert sub["rank"].between(1, 20).all()


def test_values(sub):
    assert sub["confidence"].between(0, 1).all()
    assert (sub["reason"].str.strip().str.len() > 10).all()
    assert sub["predicted_type"].isin(["phantom", "misplaced", "delisted", ""]).all()


def test_official_scorer_accepts_it(sub):
    import evaluate
    s, warnings = evaluate.load_submission(str(SUB))
    assert len(s) == len(sub)


def test_exact_size_and_full_lists(sub):
    """25 stores x 28 days x 20 = 14,000 rows; every list is full and ranked 1..20."""
    assert len(sub) == 25 * 28 * 20
    g = sub.groupby(["date", "store_id"])
    assert (g.size() == 20).all()
    assert (g["rank"].apply(lambda r: sorted(r) == list(range(1, 21)))).all()


def test_confidence_falls_with_rank(sub):
    s = sub.sort_values(["date", "store_id", "rank"])
    step = s.groupby(["date", "store_id"])["confidence"].diff().dropna()
    assert (step <= 1e-12).all()


@pytest.mark.skipif(not DATA.exists(), reason="pack data not in FULL_CODE/data")
def test_every_flag_is_a_real_shelf_that_showed_stock_the_night_before(sub):
    """Each row names a store-SKU series that exists, and the system's last known on-hand at the
    end of d-1 is > 0 (only a shelf the system thinks is stocked can be a phantom stock-out).
    A day with a missing on-hand reading keeps the previous reading, as the store system does."""
    inv = pd.read_parquet(DATA, columns=["date", "store_id", "sku_id", "on_hand_eod"])
    inv = inv[(inv["date"] >= pd.Timestamp("2026-08-01")) & inv["on_hand_eod"].notna()]
    inv = inv.astype({"store_id": str, "sku_id": str, "date": "datetime64[ns]"}).sort_values("date")
    q = sub.assign(prev=(pd.to_datetime(sub["date"]) - pd.Timedelta(days=1)).astype("datetime64[ns]"))
    q = q.astype({"store_id": str, "sku_id": str}).sort_values("prev")
    m = pd.merge_asof(q, inv.rename(columns={"date": "seen"}), left_on="prev", right_on="seen",
                      by=["store_id", "sku_id"], direction="backward")
    assert m["on_hand_eod"].notna().all()
    assert (m["on_hand_eod"] > 0).all()
