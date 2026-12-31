"""Rolling-origin backtest.

At each cut-off (30 September, the end of a US fiscal year) a model is fitted on
charge-offs already booked by that date and scored on the loans approved in the
following fiscal year.
"""

import datetime as dt

import pandas as pd

from lgd.metrics import evaluate, psi
from lgd.models import (
    LEAKY_CATEGORICAL,
    LEAKY_NUMERIC,
    FractionalLogit,
    GradientBoosting,
    all_models,
)

MIN_TRAIN, MIN_TEST = 1000, 200


def split(defaults: pd.DataFrame, cutoff_year: int):
    cutoff = pd.Timestamp(dt.date(cutoff_year, 9, 30))
    train = defaults[defaults["charge_off_date"] <= cutoff]
    test = defaults[defaults["approval_fy"] == cutoff_year + 1]
    return train, test


def run(defaults: pd.DataFrame, cutoffs, models=all_models, min_train=MIN_TRAIN, min_test=MIN_TEST):
    """Returns (per-cohort metrics, loan-level predictions)."""
    rows, preds = [], []
    for year in cutoffs:
        train, test = split(defaults, year)
        if len(train) < min_train or len(test) < min_test:
            continue
        for model in models():
            yhat = model.fit(train).predict(test)
            rows.append(
                {"test_fy": year + 1, "model": model.name, "n_train": len(train),
                 "size_psi": psi(train["size_band"], test["size_band"]),
                 **evaluate(test["severity"], yhat, test["gross_approval"])}
            )
            preds.append(test[["loan_key", "approval_fy", "severity", "gross_approval"]]
                         .assign(model=model.name, pred=yhat))
    return pd.DataFrame(rows), pd.concat(preds, ignore_index=True)


def with_leaked_fields():
    """Demonstration only: what the scores look like if the rewritten fields are used."""
    logit = FractionalLogit(LEAKY_CATEGORICAL, LEAKY_NUMERIC)
    boost = GradientBoosting(LEAKY_CATEGORICAL, LEAKY_NUMERIC)
    logit.name, boost.name = "fractional_logit_leaky", "gradient_boosting_leaky"
    return [logit, boost]
