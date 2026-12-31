import numpy as np
import pandas as pd
import pytest

from lgd import backtest, models
from lgd.metrics import evaluate, psi


def frame(n=600, seed=0):
    rng = np.random.default_rng(seed)
    approval_fy = rng.integers(2000, 2008, n)
    approval = pd.to_datetime({"year": approval_fy, "month": 3, "day": 1})
    revolver = rng.choice(["Y", "N"], n)
    return pd.DataFrame({
        "loan_key": np.arange(n), "approval_fy": approval_fy,
        "charge_off_date": approval + pd.to_timedelta(rng.integers(200, 1500, n), unit="D"),
        "severity": np.clip(np.where(revolver == "Y", 0.85, 0.6) + rng.normal(0, 0.1, n), 0.01, 1),
        "gross_approval": rng.choice([10000.0, 50000.0, 500000.0], n),
        "revolver_flag": revolver, "size_band": rng.choice(["a", "b"], n),
        "collateral_flag": rng.choice(["Y", "N"], n), "sector": rng.choice(["72", "44"], n),
        "business_type": "CORPORATION", "business_age_group": "new",
        "processing_method": "7a", "project_state": "CA",
        "guarantee_share": rng.choice([0.5, 0.75], n),
        "term_band": "037-084", "term_months": 60,
    })


def test_training_only_uses_charge_offs_known_at_the_cut_off():
    train, test = backtest.split(frame(), 2004)
    assert train["charge_off_date"].max() <= pd.Timestamp("2004-09-30")
    assert set(test["approval_fy"]) == {2005}
    assert not set(train["loan_key"]) & set(test["loan_key"])


def test_headline_models_never_see_a_rewritten_field():
    used = set(models.CATEGORICAL + models.NUMERIC + models.SEGMENT_KEYS)
    for model in models.all_models():
        used |= set(getattr(model, "cats", []) + getattr(model, "nums", []) + getattr(model, "keys", []))
    assert not used & set(models.LEAKY_CATEGORICAL + models.LEAKY_NUMERIC)
    assert {"term_months", "revolver_flag", "collateral_flag"} <= set(
        models.LEAKY_CATEGORICAL + models.LEAKY_NUMERIC)


@pytest.mark.parametrize("model", models.all_models(), ids=lambda m: m.name)
def test_predictions_are_severities(model):
    train, test = backtest.split(frame(), 2004)
    pred = model.fit(train).predict(test)
    assert len(pred) == len(test)
    assert ((pred >= 0) & (pred <= 1)).all()


def test_segment_table_shrinks_small_segments_towards_the_mean():
    train = pd.DataFrame({"g": ["a"] * 99 + ["b"], "severity": [0.5] * 99 + [1.0]})
    model = models.SegmentTable(keys=["g"], k=100).fit(train)
    pred = model.predict(pd.DataFrame({"g": ["b", "unseen"]}))
    assert pred[0] == pytest.approx((1.0 + 100 * 0.505) / 101)
    assert pred[1] == pytest.approx(0.505)


def test_metrics_on_a_hand_computed_case():
    m = evaluate([0.5, 1.0], [0.6, 0.8], [100, 300])
    assert m["bias"] == pytest.approx(-0.05)
    assert m["mae"] == pytest.approx(0.15)
    assert m["loss_ratio"] == pytest.approx((60 + 240) / (50 + 300))


def test_psi_is_zero_for_identical_mixes():
    s = pd.Series(["a", "b", "b"])
    assert psi(s, s) == pytest.approx(0)
    assert psi(s, pd.Series(["a", "a", "a"])) > 0.25
