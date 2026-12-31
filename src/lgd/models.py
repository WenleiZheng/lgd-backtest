"""Four LGD estimators behind one interface: fit(train) -> predict(test).

Hyperparameters are fixed up front. Nothing is tuned against the test cohorts.
"""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

CATEGORICAL = [
    "size_band", "sector", "business_type", "business_age_group",
    "processing_method", "project_state",
]
NUMERIC = ["log_amount", "guarantee_share"]
# These fields appear to be rewritten after charge-off (see README), so they are not
# origination features. They are kept here only to measure what using them would fake.
LEAKY_CATEGORICAL = ["term_band", "revolver_flag", "collateral_flag"]
LEAKY_NUMERIC = ["term_months"]
# The strongest of the simple tables compared, so the benchmark is not an easy one.
SEGMENT_KEYS = ["size_band", "processing_method"]


def add_numeric(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(log_amount=np.log(df["gross_approval"]))


class PortfolioMean:
    name = "portfolio_mean"

    def fit(self, train):
        self.mean = train["severity"].mean()
        return self

    def predict(self, test):
        return np.full(len(test), self.mean)


class SegmentTable:
    """Segment averages shrunk towards the portfolio mean (k pseudo-observations)."""

    name = "segment_table"

    def __init__(self, keys=SEGMENT_KEYS, k=200):
        self.keys, self.k = list(keys), k

    def fit(self, train):
        self.mean = train["severity"].mean()
        g = train.groupby(self.keys, observed=True)["severity"].agg(["sum", "count"])
        self.table = ((g["sum"] + self.k * self.mean) / (g["count"] + self.k)).rename("pred")
        return self

    def predict(self, test):
        merged = test[self.keys].merge(
            self.table, how="left", left_on=self.keys, right_index=True
        )
        return merged["pred"].fillna(self.mean).to_numpy()


class FractionalLogit:
    """Quasi-binomial GLM (Papke-Wooldridge): predictions stay inside (0, 1)."""

    name = "fractional_logit"

    def __init__(self, extra_cats=(), extra_nums=()):
        # state is left out of the linear model: 50+ sparse dummies
        self.cats = [c for c in CATEGORICAL if c != "project_state"] + list(extra_cats)
        self.nums = NUMERIC + list(extra_nums)

    def _design(self, df, fit=False):
        df = add_numeric(df)
        if fit:
            self.fill = df[self.nums].median()
        num = df[self.nums].fillna(self.fill)
        if fit:
            self.mu, self.sd = num.mean(), num.std().replace(0, 1)
            self.enc = OneHotEncoder(
                drop="first", min_frequency=100, handle_unknown="infrequent_if_exist",
                sparse_output=False,
            ).fit(df[self.cats])
        X = np.column_stack([((num - self.mu) / self.sd).to_numpy(), self.enc.transform(df[self.cats])])
        return sm.add_constant(X, has_constant="add")

    def fit(self, train):
        X = self._design(train, fit=True)
        self.result = sm.GLM(train["severity"].to_numpy(), X, family=sm.families.Binomial()).fit()
        return self

    def predict(self, test):
        return self.result.predict(self._design(test))


class GradientBoosting:
    name = "gradient_boosting"

    def __init__(self, extra_cats=(), extra_nums=()):
        self.cats = CATEGORICAL + list(extra_cats)
        self.nums = NUMERIC + list(extra_nums)

    def _design(self, df):
        df = add_numeric(df)
        return np.column_stack([df[self.nums].to_numpy(float), self.enc.transform(df[self.cats])])

    def fit(self, train):
        self.enc = OrdinalEncoder(
            handle_unknown="use_encoded_value", unknown_value=np.nan,
            encoded_missing_value=np.nan, max_categories=250,
        ).fit(train[self.cats])
        mask = [False] * len(self.nums) + [True] * len(self.cats)
        self.model = HistGradientBoostingRegressor(
            categorical_features=mask, max_iter=200, learning_rate=0.05,
            max_leaf_nodes=31, min_samples_leaf=200, early_stopping=False, random_state=0,
        ).fit(self._design(train), train["severity"])
        return self

    def predict(self, test):
        return np.clip(self.model.predict(self._design(test)), 0, 1)


def all_models():
    return [PortfolioMean(), SegmentTable(), FractionalLogit(), GradientBoosting()]
