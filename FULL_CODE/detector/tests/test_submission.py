"""The submitted file follows every format rule of the README checklist."""
import pandas as pd
import pytest

from stocksentry import config

SUB = config.SUBMISSION_DIR / "R1_predictions.csv"
pytestmark = pytest.mark.skipif(not SUB.exists(), reason="run run_pipeline.py first")


@pytest.fixture(scope="module")
def sub():
    return pd.read_csv(SUB, dtype={"predicted_type": str}, keep_default_na=False)


def test_columns(sub):
    assert list(sub.columns) == ["date", "store_id", "sku_id", "rank", "confidence", "reason", "predicted_type"]


def test_every_date_and_store(sub):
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
